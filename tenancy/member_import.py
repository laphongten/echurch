"""Bounded template XLSX import; no persisted upload, formula or external links."""
from collections import Counter
from datetime import date, timedelta
from hashlib import sha256
from io import BytesIO
import re
import secrets
from xml.etree import ElementTree as ET
from zipfile import ZipFile, BadZipFile

from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, transaction
from django.utils import timezone

from accounts.security import normalize_identity
from .member_xlsx import member_workbook, NS, REL
from .models import AuditEvent
from .organization import authorized
from .people import (allowed, clean_intake, duplicates, digest_data, intake_branches,
                     persist_intake, phone_key, CIRCUMSTANCES)

MAX_BYTES = 10 * 1024 * 1024
MAX_XML = 64 * 1024 * 1024
MAX_ROWS = 5000
SALT = "person-import"
ACTIONS = ["person.create", "person.import"]
COLUMNS = (
    ("full_name", "Họ tên"), ("gender", "Giới tính"), ("address", "Địa chỉ"),
    ("birth_date", "Ngày sinh"), ("phone", "Điện thoại"), ("email", "Email"),
    ("marital", "Hôn nhân"), ("belief_date", "Ngày tin Chúa"),
    ("baptism_date", "Ngày Báp-tem"), ("baptism_place", "Nơi Báp-tem"),
    ("state", "Trạng thái"), ("reason", "Nguyên nhân ngưng"),
    ("note", "Ghi chú ngưng"), ("new_believer", "Mới tin Chúa"), ("branch", "Chi Phái"),
)
LEGACY_COLUMNS = COLUMNS
COLUMNS = (*COLUMNS, *CIRCUMSTANCES.items())
DATES = {"birth_date", "belief_date", "baptism_date"}


def require_identity(principal):
    if not allowed(principal, "person.view", "identity"):
        raise PermissionDenied()


def import_access(raw):
    with authorized(raw, ACTIONS) as (principal, _):
        require_identity(principal)


def import_template(raw):
    with authorized(raw, ACTIONS) as (principal, _):
        require_identity(principal)
        return member_workbook(COLUMNS, [], [
            ("Hướng dẫn", "Nhập vào sheet Tín Hữu, giữ nguyên hàng tiêu đề."),
            ("Bắt buộc", "Họ tên, Giới tính (Nam/Nữ), Địa chỉ. Trạng thái trống mặc định Đang sinh hoạt."),
            ("Ngày", "YYYY-MM-DD hoặc ô ngày Excel; điện thoại nhập dạng Text để giữ số 0."),
            ("Trạng thái", "Đang sinh hoạt / Ngưng sinh hoạt / Qua đời. Ngưng cần nguyên nhân."),
            ("Mới tin Chúa", "Có / Không; Ngày tin Chúa và ngày Báp-tem có thể để trống."),
            ("Hoàn cảnh đặc biệt", "Mỗi cột Có / Không; có thể chọn nhiều tiêu chí."),
            ("Chi Phái", "Tên chính xác CP đang hoạt động, trống là Ngoài Chi Phái."),
            ("Giới hạn", "5.000 dòng, 10 MiB; không công thức, macro, liên kết ngoài."),
            ("Xác nhận", "Tải lại đúng file đã xem trước; chỉ chọn dòng đã kiểm tra."),
        ])


def read_upload(upload):
    if upload is None or not upload.name.lower().endswith(".xlsx") or upload.size > MAX_BYTES:
        raise ValidationError("Chọn file .xlsx không quá 10 MiB.")
    data = upload.read(MAX_BYTES + 1)
    if not data or len(data) > MAX_BYTES:
        raise ValidationError("File không hợp lệ hoặc quá 10 MiB.")
    return data


def tag(name):
    return f"{{{NS}}}{name}"


def parse_xml(data):
    # Accept UTF-8 OOXML only; reject DTD/entities before parsing.
    try:
        content = data.decode("utf-8-sig")
    except UnicodeError as exc:
        raise ValidationError("XML trong Excel không hợp lệ.") from exc
    if "\x00" in content or re.search(r"<!\s*(?:DOCTYPE|ENTITY)", content, re.I):
        raise ValidationError("Excel chứa nội dung XML không an toàn.")
    try:
        return ET.fromstring(content)
    except ET.ParseError as exc:
        raise ValidationError("Cấu trúc XML Excel không hợp lệ.") from exc


def parse_xlsx(data):
    if len(data) > MAX_BYTES or not data.startswith(b"PK\x03\x04"):
        raise ValidationError("File Excel không hợp lệ hoặc quá giới hạn.")
    try:
        with ZipFile(BytesIO(data)) as archive:
            infos = archive.infolist()
            names = {item.filename for item in infos}
            if len(infos) > 128 or len(names) != len(infos) or sum(x.file_size for x in infos) > MAX_XML:
                raise ValidationError("Excel có cấu trúc nén vượt giới hạn.")
            if any(x.flag_bits & 1 or x.filename.startswith("/") or "\\" in x.filename
                   or ".." in x.filename.split("/") for x in infos):
                raise ValidationError("Excel chứa thành phần không an toàn.")
            # Only normal, passive spreadsheet parts. No arbitrary embedded
            # objects, external links, drawings, macros or binary payloads.
            valid_part = re.compile(r"(?:\[Content_Types\]\.xml|_rels/\.rels|docProps/(?:app|core|custom)\.xml|xl/(?:workbook\.xml|_rels/workbook\.xml\.rels|styles\.xml|sharedStrings\.xml|theme/theme[0-9]+\.xml|worksheets/sheet[0-9]+\.xml))")
            if any(not valid_part.fullmatch(name) for name in names):
                raise ValidationError("Excel chứa thành phần ngoài mẫu hoặc nội dung hoạt động.")
            roots = {name: parse_xml(archive.read(name)) for name in names}
    except (BadZipFile, KeyError, RuntimeError, NotImplementedError, OSError, ValueError) as exc:
        raise ValidationError("Không đọc được file Excel.") from exc
    for name, root in roots.items():
        for node in root.iter():
            local = node.tag.rsplit("}", 1)[-1]
            if local in ("f", "formula", "formula1", "formula2", "definedName", "externalReference", "hyperlink", "oleObject"):
                raise ValidationError("Excel không được chứa công thức hoặc liên kết ngoài.")
            if node.get("TargetMode", "").lower() == "external" or "macroenabled" in node.get("ContentType", "").lower():
                raise ValidationError("Excel không được chứa macro hoặc liên kết ngoài.")
    book = roots.get("xl/workbook.xml")
    rels = roots.get("xl/_rels/workbook.xml.rels")
    if book is None or rels is None:
        raise ValidationError("Thiếu cấu trúc workbook.")
    sheets = [node for node in book.iter(tag("sheet")) if node.get("name") == "Tín Hữu"]
    if len(sheets) != 1:
        raise ValidationError("Cần đúng một sheet Tín Hữu theo mẫu.")
    rid = sheets[0].get(f"{{{REL}}}id")
    targets = [node.get("Target","") for node in rels if node.get("Id") == rid and node.get("Type","").endswith("/worksheet")]
    if len(targets) != 1:
        raise ValidationError("Không xác định được sheet Tín Hữu.")
    target = targets[0]
    target = target.lstrip("/") if target.startswith("/") else "xl/" + target
    if not re.fullmatch(r"xl/worksheets/sheet[0-9]+\.xml", target) or target not in roots:
        raise ValidationError("Sheet không hợp lệ.")
    strings = roots.get("xl/sharedStrings.xml")
    shared = ["".join(t.text or "" for t in node.iter(tag("t"))) for node in strings] if strings is not None else []
    prop = book.find(tag("workbookPr"))
    origin = date(1904,1,1) if prop is not None and prop.get("date1904") in ("1","true") else date(1899,12,30)
    output = []
    seen = set()
    for row in roots[target].iter(tag("row")):
        number = row.get("r","")
        if not number.isascii() or not number.isdecimal() or len(number)>5 or not 1 <= int(number) <= MAX_ROWS+1:
            raise ValidationError("Excel vượt 5.000 dòng hoặc sai số dòng.")
        number = int(number)
        if number in seen:
            raise ValidationError("Dòng Excel trùng vị trí.")
        seen.add(number)
        values = {}
        errors = []
        for cell in row.findall(tag("c")):
            ref = re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]{0,4})",cell.get("r",""))
            if not ref or int(ref[2]) != number:
                raise ValidationError("Vị trí ô Excel không hợp lệ.")
            value = cell.findtext(tag("v"), default="")
            typ = cell.get("t","n")
            if typ == "inlineStr":
                value = "".join(t.text or "" for t in cell.iter(tag("t")))
            elif typ == "s":
                if not value.isascii() or not value.isdecimal() or len(value)>8 or int(value)>=len(shared):
                    raise ValidationError("Chuỗi Excel không hợp lệ.")
                value = shared[int(value)]
            elif typ not in ("n","str","d","b"):
                errors.append("Kiểu dữ liệu ô không được hỗ trợ.")
            if not value:
                continue
            col = ref[1]
            if len(col)!=1 or not 0 <= ord(col)-65 < len(COLUMNS) or col in values:
                raise ValidationError("Có cột ngoài mẫu hoặc ô trùng.")
            if len(value)>1000:
                errors.append("Giá trị ô quá dài.")
            key = COLUMNS[ord(col)-65][0]
            if number != 1 and typ == "n":
                if key in DATES and re.fullmatch(r"[0-9]{1,7}(?:\.0+)?",value):
                    try:
                        serial = int(value.split(".")[0])
                        if origin.year == 1899 and serial == 60:
                            raise ValueError()
                        value = (origin + timedelta(days=serial + (1 if origin.year == 1899 and serial < 60 else 0))).isoformat()
                    except (ValueError, OverflowError):
                        errors.append("Ngày Excel không hợp lệ.")
                else:
                    errors.append("Nhập ô dạng văn bản; điện thoại cần giữ số 0.")
            if typ == "d" and key in DATES:
                value = value.split("T")[0]
            elif typ == "b" and key in ("new_believer", *CIRCUMSTANCES) and value in ("0","1"):
                value = "Có" if value == "1" else "Không"
            elif typ in ("d","b"):
                errors.append("Kiểu dữ liệu không đúng cột.")
            values[col] = value.strip()
        if number == 1:
            labels = [values.get(chr(65+i), "") for i in range(len(COLUMNS))]
            valid_headers = ([label for _, label in COLUMNS],
                             [label for _, label in LEGACY_COLUMNS] + [""] * len(CIRCUMSTANCES))
            if errors or labels not in valid_headers:
                raise ValidationError("Tiêu đề không đúng mẫu.")
            output.append((number, {}, []))
        elif values or errors:
            output.append((number,{key:values.get(chr(65+i),"") for i,(key,_) in enumerate(COLUMNS)},errors))
    output.sort(key=lambda x:x[0])
    if not output or output[0][0] != 1 or len(output)<2:
        raise ValidationError("File thiếu tiêu đề hoặc chưa có dữ liệu.")
    return output[1:]


def prepare(principal, data):
    require_identity(principal)
    raw_rows = parse_xlsx(data)
    branches = intake_branches(principal) or []
    names = {}
    for pk,name in branches:
        names.setdefault(normalize_identity(name),[]).append(pk)
    name_counts = Counter(normalize_identity(row["full_name"]) for _,row,_ in raw_rows if row["full_name"])
    phone_counts = Counter(phone_key(row["phone"]) for _,row,_ in raw_rows if phone_key(row["phone"]))
    plans = {}
    results = []
    fingerprints = []
    for number, row, errors in raw_rows:
        errors = list(errors)
        name = row["full_name"]
        cp = row.pop("branch")
        branch = names.get(normalize_identity(cp),[]) if cp else []
        if cp and len(branch)!=1:
            errors.append("Chi Phái không tồn tại, ngừng hoạt động hoặc ngoài quyền.")
        row["branch"] = str(branch[0]) if len(branch)==1 else ""
        gender = {"nam":"male","nữ":"female","male":"male","female":"female"}
        states = {"đang sinh hoạt":"active","ngưng sinh hoạt":"inactive","qua đời":"deceased",
                  "active":"active","inactive":"inactive","deceased":"deceased","":"active"}
        row["gender"] = gender.get(row["gender"].casefold(),"")
        row["state"] = states.get(row["state"].casefold(),"")
        believer = row["new_believer"].casefold()
        if believer not in ("","có","không","yes","no","true","false"):
            errors.append("Mới tin Chúa phải là Có hoặc Không.")
        row["new_believer"] = believer in ("có","yes","true")
        for key in CIRCUMSTANCES:
            value = row[key].casefold()
            if value not in ("", "có", "không", "yes", "no", "true", "false"):
                errors.append("Hoàn cảnh đặc biệt phải là Có hoặc Không.")
            row[key] = value in ("có", "yes", "true")
        row["effective_on"] = timezone.localdate().isoformat()
        if not name or not row["gender"] or not row["address"] or not row["state"]:
            errors.append("Thiếu hoặc sai họ tên, giới tính, địa chỉ, trạng thái.")
        candidates = []
        cleaned = None
        if not errors:
            try:
                cleaned = clean_intake(principal,row)
                candidates = duplicates(principal.tenant_id,cleaned)
            except PermissionDenied:
                errors.append("Không có quyền nhập trường hoặc quan hệ tương ứng.")
            except ValidationError:
                errors.append("Thông tin không hợp lệ: kiểm tra ngày, trạng thái và trường dữ liệu.")
        repeated = (bool(name) and name_counts[normalize_identity(name)]>1) or (
            bool(phone_key(row["phone"])) and phone_counts[phone_key(row["phone"])]>1)
        if repeated:
            errors.append("Nghi trùng giữa các dòng; sửa file hoặc xác minh qua hồ sơ nguồn.")
        suspected = bool(candidates)
        warning = "Thiếu ngày sinh; cần bổ sung và kiểm tra phân Ban." if not row["birth_date"] else ""
        if not errors and cleaned:
            plans[number] = (cleaned, suspected)
        results.append({"number":number,"name":name,"branch":cp or "Ngoài Chi Phái",
                        "errors":errors,"suspected":suspected,"warning":warning})
        fingerprints.append([number,errors,digest_data(cleaned,candidates) if cleaned else None])
    proof = {"tenant":principal.tenant_id,"actor":principal.account_id,
             "file":sha256(data).hexdigest(),"digest":digest_data(fingerprints,[])}
    return plans,results,proof


def preview_import(raw,data):
    with authorized(raw,ACTIONS) as (principal,_):
        from .context import admit_excel_work
        admit_excel_work()
        plans,rows,proof = prepare(principal,data)
        # Each preview is a distinct operation, even with identical file bytes.
        proof["nonce"]=secrets.token_hex(16)
        return {"rows":rows,"count":len(plans),"token":signing.dumps(proof,salt=SALT)}


def confirm_import(raw,data,token,selected,verified):
    with authorized(raw,ACTIONS) as (principal,_):
        from .context import admit_excel_work
        admit_excel_work()
        plans,rows,proof = prepare(principal,data)
        try:
            signed = signing.loads(token,salt=SALT,max_age=1800)
        except signing.BadSignature as exc:
            raise ValidationError("Xem trước không hợp lệ hoặc hết hạn.") from exc
        if not isinstance(signed,dict):
            raise ValidationError("Xem trước không hợp lệ.")
        nonce=signed.pop("nonce",None)
        if not isinstance(nonce,str) or not re.fullmatch(r"[0-9a-f]{32}",nonce):
            raise ValidationError("Xem trước cũ hoặc không hợp lệ; cần xem trước lại.")
        if signed != proof:
            raise ValidationError("File, dữ liệu hoặc quyền đã thay đổi; cần xem trước lại.")
        # resolved_session holds the tenant guard lock throughout this transaction.
        # The append-only success audit consumes this nonce in the same commit as
        # the imported rows. Never retain the raw signed token or raw nonce.
        confirmation_digest=sha256(nonce.encode("ascii")).hexdigest()
        if AuditEvent.objects.filter(tenant_id=principal.tenant_id,actor_id=principal.account_id,
                action="person.import",object_kind="person_list",object_id=proof["file"],result="success",
                after__confirmation_digest=confirmation_digest).exists():
            raise ValidationError("Lần xác nhận này đã được sử dụng; cần xem trước lại.")
        def numbers(values):
            if len(values)>MAX_ROWS or any(not re.fullmatch(r"[1-9][0-9]{0,4}",v) for v in values):
                raise ValidationError("Lựa chọn dòng không hợp lệ.")
            ids = set(map(int,values))
            if len(ids)!=len(values):
                raise ValidationError("Dòng được chọn trùng.")
            return ids
        ids,checks = numbers(selected),numbers(verified)
        if not ids or not ids.issubset(plans) or not checks.issubset(ids) or any(plans[n][1] and n not in checks for n in ids):
            raise ValidationError("Chỉ nhập dòng hợp lệ; cần xác minh từng dòng nghi trùng.")
        # A savepoint rolls back the whole selected batch on write failure.
        # Do not return a success count for any row from a rolled-back batch.
        try:
            with transaction.atomic():
                for number in sorted(ids):
                    cleaned,suspected = plans[number]
                    persist_intake(principal,cleaned,suspected)
        except DatabaseError as exc:
            raise ValidationError("Lỗi lưu dữ liệu. Không có dòng nào trong lần xác nhận được nhập.") from exc
        for row in rows:
            row["saved"] = row["number"] in ids
        AuditEvent.objects.create(tenant_id=principal.tenant_id,actor_id=principal.account_id,
            action="person.import",object_kind="person_list",object_id=proof["file"],result="success",
            after={"rows":len(rows),"saved":len(ids),"skipped":len(rows)-len(ids),
                   "confirmation_digest":confirmation_digest})
        return {"rows":rows,"saved":len(ids),"skipped":len(rows)-len(ids)}
