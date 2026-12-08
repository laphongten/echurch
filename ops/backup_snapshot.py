"""D-103 snapshot capture primitive (staging only; caller encrypts and publishes).

The database dump and file manifest share one exported read-only snapshot.
Linked bytes are immutable; missing, unsafe or altered bytes fail the entire
capture. The caller must coordinate physical retention and preserve the
snapshot until pg_dump finishes. Never publish the plaintext staging tree.
"""
from contextlib import contextmanager
from datetime import timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import uuid


@contextmanager
def _private_root(path):
    root = Path(path)
    if not root.is_absolute() or root.resolve() != root:
        raise ValueError("Unsafe source root")
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise ValueError("Source root is not private")
        yield fd
    finally:
        os.close(fd)


def _copy_linked(directory, name, size, digest, dest):
    if not isinstance(size, int) or not 0 < size <= 10 * 1024 * 1024:
        raise ValueError("Invalid linked file size")
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("Invalid linked file digest")
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    with os.fdopen(fd, "rb") as source:
        info = os.fstat(source.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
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
                     source_commit, dump_database):
    """Capture an unpublished private staging tree, or fail without a tree.

    conn: fresh autocommit psycopg connection with authorized full backup reads.
    dump_database(snapshot_id, path): trusted caller runs pg_dump -Fc
    --snapshot=<snapshot_id> on the SAME database, raises on any error.
    Physical file retention must not delete referenced bytes during capture.
    Caller owns encryption, atomic publication, job lock and offsite transfer.
    """
    if not conn.autocommit or not re.fullmatch(r"[0-9a-f]{40}", source_commit):
        raise ValueError("Invalid snapshot configuration")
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
        with _private_root(private_root) as private_fd, _private_root(evidence_root) as evidence_fd:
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
                                         name, size, digest, path)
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
