"""D-103 snapshot capture primitive (staging only; caller encrypts and publishes).

The database dump and file manifest share one exported read-only snapshot.
Linked bytes are immutable; missing, unsafe or altered bytes fail the entire
capture. The caller must coordinate physical retention and preserve the
snapshot until pg_dump finishes. Never publish the plaintext staging tree.
"""
from contextlib import contextmanager
from datetime import timezone
import fcntl
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile
import uuid


@contextmanager
def _private_root(path, *, owner_uid=None):
    expected_uid = os.geteuid() if owner_uid is None else owner_uid
    root = Path(path)
    if not root.is_absolute() or root.resolve() != root:
        raise ValueError("Unsafe source root")
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if info.st_uid != expected_uid or info.st_mode & 0o077:
            raise ValueError("Source root is not private")
        yield fd
    finally:
        os.close(fd)


def _copy_linked(directory, name, size, digest, dest, *, owner_uid=None):
    expected_uid = os.geteuid() if owner_uid is None else owner_uid
    if not isinstance(size, int) or not 0 < size <= 10 * 1024 * 1024:
        raise ValueError("Invalid linked file size")
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("Invalid linked file digest")
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    with os.fdopen(fd, "rb") as source:
        info = os.fstat(source.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != expected_uid
                or info.st_mode & 0o077 or info.st_size != size):
            raise ValueError("Unsafe linked file")
        calculated = hashlib.sha256()
        count = 0
        out = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(out, "wb") as target:
            while chunk := source.read(65536):
                count += len(chunk)
                if count > size:
                    raise ValueError("Linked file grew")
                calculated.update(chunk)
                target.write(chunk)
            if count != size or calculated.hexdigest() != digest:
                raise ValueError("Linked file differs from snapshot")
            target.flush()
            os.fsync(target.fileno())


# Fixed schema names, never from caller input. Include retired versions and
# both kinds of evidence. No orphan or staged upload is treated as a DB link.
_QUERIES = (
    ("private", False, "SELECT storage_key, size, digest, media_type FROM public.tenancy_privatefile"),
    ("private", True, "SELECT storage_key, size, digest, media_type FROM public.finance_entryreceipt"),
    ("private", True, "SELECT storage_key, size, digest, media_type FROM public.finance_transferreceipt"),
    ("evidence", False, "SELECT storage_key, file_size, file_digest, 'image/png' FROM public.tenancy_registrationevidence WHERE storage_key IS NOT NULL"),
    ("evidence", False, "SELECT storage_key, file_size, file_digest, 'image/png' FROM public.tenancy_recoveryevidence WHERE storage_key IS NOT NULL"),
)


def capture_snapshot(conn, *, private_root, evidence_root, destination,
                     source_commit, dump_database, source_owner_uid=None):
    """Capture an unpublished private staging tree, or fail without a tree.

    conn: fresh autocommit psycopg connection with authorized full backup reads.
    dump_database(snapshot_id, path): trusted caller runs pg_dump -Fc
    --snapshot=<snapshot_id> on the SAME database, raises on any error.
    source_owner_uid: optional trusted deployment UID of both source roots and
    linked files. Defaults to the backup process UID. A separate backup service
    needs its own authorized read access; no source mode/ownership is changed.
    Output, lock and key ownership checks remain tied to the backup process.
    Physical file retention must not delete referenced bytes during capture.
    Caller owns encryption, atomic publication, job lock and offsite transfer.
    """
    if not conn.autocommit or not re.fullmatch(r"[0-9a-f]{40}", source_commit):
        raise ValueError("Invalid snapshot configuration")
    if source_owner_uid is not None and (type(source_owner_uid) is not int or source_owner_uid < 0):
        raise ValueError("Invalid source owner UID")
    dest = Path(destination)
    if not dest.is_absolute() or dest.parent.resolve() != dest.parent:
        raise ValueError("Unsafe staging destination")
    parent = dest.parent.stat()
    if parent.st_uid != os.geteuid() or parent.st_mode & 0o077:
        raise ValueError("Staging parent is not private")
    roots = (Path(private_root).resolve(), Path(evidence_root).resolve())
    if (roots[0] == roots[1] or roots[0] in roots[1].parents
            or roots[1] in roots[0].parents
            or any(dest == root or root in dest.parents or dest in root.parents for root in roots)):
        raise ValueError("Overlapping storage roots")
    dest.mkdir(mode=0o700, exist_ok=False)
    try:
        for kind in ("private", "evidence"):
            (dest / kind).mkdir(mode=0o700)
        entries = []
        with (_private_root(private_root, owner_uid=source_owner_uid) as private_fd,
              _private_root(evidence_root, owner_uid=source_owner_uid) as evidence_fd):
            with conn.transaction():
                conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
                # Fail rather than silently dump a subset when the backup role
                # has inadequate privileges under forced tenant RLS.
                conn.execute("SET LOCAL row_security = off")
                snapshot_id, captured = conn.execute(
                    "SELECT pg_export_snapshot(), transaction_timestamp()"
                ).fetchone()
                for index, (kind, receipt, query) in enumerate(_QUERIES):
                    with conn.cursor(name=f"backup_links_{index}") as cursor:
                        cursor.execute(query)
                        for key, size, digest, media in cursor:
                            suffix = {"image/png": ".png", "application/pdf": ".pdf"}.get(media)
                            if suffix is None or (not receipt and suffix != ".png"):
                                raise ValueError("Invalid linked file type")
                            name = ("receipt-" if receipt else "") + uuid.UUID(str(key)).hex + suffix
                            path = dest / kind / name
                            _copy_linked(private_fd if kind == "private" else evidence_fd,
                                         name, size, digest, path, owner_uid=source_owner_uid)
                            entries.append({"path": kind + "/" + name, "size": size, "sha256": digest})
                dump_database(snapshot_id, dest / "db.dump")
                with (dest / "db.dump").open("rb") as archive:
                    if archive.read(5) != b"PGDMP":
                        raise ValueError("Not a PostgreSQL custom dump")
                os.chmod(dest / "db.dump", 0o600)
        metadata = {
            "source_commit": source_commit,
            "snapshot_utc": captured.astimezone(timezone.utc).isoformat(),
            "files": sorted(entries, key=lambda item: item["path"]),
        }
        fd = os.open(dest / "metadata.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            json.dump(metadata, output, ensure_ascii=True, sort_keys=True)
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        return len(entries)
    except BaseException:
        # Only the newly created isolated staging directory; no source mutation.
        shutil.rmtree(dest)
        raise


@contextmanager
def backup_job_lock(directory):
    """One stable lock shared by capture, publication and physical retention.

    All scheduled backup/retention callers must use the same private directory.
    Never unlink the lock inode. A competing job fails immediately.
    """
    with _private_root(directory) as fd:
        lock = os.open(".backup.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK,
                       0o600, dir_fd=fd)
        try:
            info = os.fstat(lock)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                    or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1):
                raise ValueError("Unsafe backup lock")
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield
        finally:
            os.close(lock)


def _backup_key(path):
    key = Path(path)
    with _private_root(key.parent) as directory:
        fd = os.open(key.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(fd, "rb") as source:
            info = os.fstat(source.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                    or stat.S_IMODE(info.st_mode) != 0o600):
                raise ValueError("Unsafe encryption key file")
            secret = source.read(66).removesuffix(b"\n")
            if not re.fullmatch(rb"[0-9a-f]{64}", secret):
                raise ValueError("Expected a 32-byte random key encoded as lowercase hex")
            return secret


def _ciphertext_proof(path, secret):
    # Domain separate the authentication key from the encryption passphrase.
    auth_key = hmac.digest(bytes.fromhex(secret.decode("ascii")), b"echurch-backup-auth-v1", "sha256")
    checksum = hashlib.sha256()
    mac = hmac.new(auth_key, b"echurch-backup-ciphertext-v1\0", "sha256")
    with Path(path).open("rb") as source:
        while chunk := source.read(1024 * 1024):
            checksum.update(chunk)
            mac.update(chunk)
    return {"sha256": checksum.hexdigest(), "hmac_sha256": mac.hexdigest()}


def verify_encrypted_bundle(bundle, key_file):
    """Authenticate ciphertext before any decryption or extraction."""
    bundle = Path(bundle)
    secret = _backup_key(key_file)
    proof = json.loads((bundle / "proof.json").read_text(encoding="utf-8"))
    expected = _ciphertext_proof(bundle / "snapshot.enc", secret)
    if set(proof) != set(expected) or not all(
            isinstance(proof[k], str) and hmac.compare_digest(proof[k], v)
            for k, v in expected.items()):
        raise ValueError("Encrypted backup verification failed")
    return expected


def publish_encrypted_backup(*, lock_root, output_root, key_file, capture):
    """Capture under a job lock and atomically expose only authenticated ciphertext.

    capture(path) is the authorized, same-snapshot capture callback. A failure
    leaves no newly published bundle. Callers must not sync hidden staging
    directories; offsite transfer must copy only completed bundle directories.
    This primitive does not configure timers, retention, remote or credentials.
    """
    root = Path(output_root)
    with _private_root(root) as output_fd, backup_job_lock(lock_root):
        secret = _backup_key(key_file)
        final = root / ("snapshot-" + uuid.uuid4().hex)
        with tempfile.TemporaryDirectory(prefix=".capture-", dir=root) as temporary:
            work = Path(temporary)
            staging = work / "plain"
            capture(staging)
            sealed = work / "sealed"
            sealed.mkdir(mode=0o700)
            archive = sealed / "snapshot.enc"
            # Pass the key over a private pipe, not argv or environment.
            read_fd, write_fd = os.pipe()
            try:
                os.write(write_fd, secret + b"\n")
            finally:
                os.close(write_fd)
            try:
                fd = os.open(archive, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
                with os.fdopen(fd, "wb") as target:
                    with subprocess.Popen(["openssl", "enc", "-aes-256-cbc", "-salt",
                            "-pbkdf2", "-iter", "200000", "-pass", f"fd:{read_fd}"],
                            pass_fds=(read_fd,), stdin=subprocess.PIPE, stdout=target) as encrypt:
                        try:
                            with tarfile.open(fileobj=encrypt.stdin, mode="w|") as tar:
                                for name in ("db.dump", "metadata.json", "private", "evidence"):
                                    tar.add(staging / name, arcname=name)
                            encrypt.stdin.close()
                            if encrypt.wait() != 0:
                                raise RuntimeError("Backup encryption failed")
                        finally:
                            if encrypt.poll() is None:
                                encrypt.kill()
                                encrypt.wait()
                    target.flush()
                    os.fsync(target.fileno())
            finally:
                os.close(read_fd)
            if archive.stat().st_size == 0:
                raise ValueError("Empty encrypted backup")
            proof = _ciphertext_proof(archive, secret)
            fd = os.open(sealed / "proof.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as target:
                json.dump(proof, target, sort_keys=True)
                target.write("\n")
                target.flush()
                os.fsync(target.fileno())
            verify_encrypted_bundle(sealed, key_file)
            with _private_root(sealed) as sealed_fd:
                os.fsync(sealed_fd)
            # Unique name plus the shared lock prevents cooperating writers
            # from replacing a previously completed backup.
            if final.exists():
                raise FileExistsError("Backup destination already exists")
            sealed.rename(final)
            os.fsync(output_fd)
            return final


def unpack_encrypted_backup(bundle, *, key_file, destination):
    """Verify a private copy, then extract only the fixed snapshot layout.

    Destination must be a new directory in a private parent. This never
    restores into a live database or file store. Caller must budget disk
    for a ciphertext copy and extracted data and validate the restored DB.
    """
    dest = Path(destination)
    with _private_root(dest.parent):
        if dest.exists() or dest.is_symlink():
            raise FileExistsError("Restore destination already exists")
        with tempfile.TemporaryDirectory(prefix=".restore-", dir=dest.parent) as temporary:
            work = Path(temporary)
            sealed = work / "sealed"
            sealed.mkdir(mode=0o700)
            with _private_root(bundle) as source_fd:
                for name in ("snapshot.enc", "proof.json"):
                    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                                 dir_fd=source_fd)
                    with os.fdopen(fd, "rb") as source:
                        info = os.fstat(source.fileno())
                        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                                or info.st_mode & 0o077):
                            raise ValueError("Unsafe backup artifact")
                        if name == "proof.json" and info.st_size > 4096:
                            raise ValueError("Oversized proof")
                        target_fd = os.open(sealed / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                        with os.fdopen(target_fd, "wb") as target:
                            shutil.copyfileobj(source, target, 1024 * 1024)
            verify_encrypted_bundle(sealed, key_file)
            secret = _backup_key(key_file)
            staging = work / "restored"
            staging.mkdir(mode=0o700)
            for name in ("private", "evidence"):
                (staging / name).mkdir(mode=0o700)
            seen = set()
            actual = {}
            read_fd, write_fd = os.pipe()
            try:
                os.write(write_fd, secret + b"\n")
            finally:
                os.close(write_fd)
            try:
                with subprocess.Popen(["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2",
                        "-iter", "200000", "-pass", f"fd:{read_fd}",
                        "-in", str(sealed / "snapshot.enc")], pass_fds=(read_fd,),
                        stdout=subprocess.PIPE) as decrypt:
                    try:
                        with tarfile.open(fileobj=decrypt.stdout, mode="r|") as archive:
                            for member in archive:
                                name = member.name
                                if name in seen:
                                    raise ValueError("Duplicate archive member")
                                seen.add(name)
                                if member.isdir() and name in ("private", "evidence"):
                                    continue
                                linked = re.fullmatch(
                                    r"(?:private/(?:[0-9a-f]{32}\.png|receipt-[0-9a-f]{32}\.(?:png|pdf))|evidence/[0-9a-f]{32}\.png)",
                                    name)
                                if not member.isfile() or not (linked or name in ("db.dump", "metadata.json")):
                                    raise ValueError("Unexpected archive member")
                                if linked and not 0 < member.size <= 10 * 1024 * 1024:
                                    raise ValueError("Invalid linked member size")
                                digest = hashlib.sha256()
                                count = 0
                                fd = os.open(staging / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                                with os.fdopen(fd, "wb") as target, archive.extractfile(member) as source:
                                    while chunk := source.read(65536):
                                        count += len(chunk)
                                        digest.update(chunk)
                                        target.write(chunk)
                                    target.flush()
                                    os.fsync(target.fileno())
                                if count != member.size:
                                    raise ValueError("Incomplete archive member")
                                if linked:
                                    actual[name] = (count, digest.hexdigest())
                        # Drain tar padding and final cipher block before wait.
                        while decrypt.stdout.read(65536):
                            pass
                        if decrypt.wait() != 0:
                            raise ValueError("Backup decryption failed")
                    finally:
                        if decrypt.poll() is None:
                            decrypt.kill()
                            decrypt.wait()
            finally:
                os.close(read_fd)
            if not {"db.dump", "metadata.json", "private", "evidence"} <= seen:
                raise ValueError("Incomplete snapshot layout")
            with (staging / "db.dump").open("rb") as database:
                if database.read(5) != b"PGDMP":
                    raise ValueError("Invalid database dump")
            metadata = json.loads((staging / "metadata.json").read_text(encoding="utf-8"))
            if set(metadata) != {"source_commit", "snapshot_utc", "files"}:
                raise ValueError("Invalid metadata")
            expected = {item["path"]: (item["size"], item["sha256"]) for item in metadata["files"]}
            if len(expected) != len(metadata["files"]) or actual != expected:
                raise ValueError("Restored files differ from manifest")
            if dest.exists() or dest.is_symlink():
                raise FileExistsError("Restore destination already exists")
            staging.rename(dest)
            return metadata
