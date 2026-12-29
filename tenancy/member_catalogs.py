"""Tenant-local presentation catalogues. Stable values are never deleted.

Only mapped values are supplied to existing business services. Catalogues
without a source workflow are stored separately from operational records.
"""
import uuid
from django.core.exceptions import ValidationError
from .models import Tenant
from .scope_policy import Scope, permission_tuple_exists

# group, title, linkage, initial stable values
DEFINITIONS = {
    "status": ("Tín hữu", "Tình trạng sinh hoạt", "state", (("active","Đang sinh hoạt"),("inactive","Ngưng sinh hoạt"),("deceased","Qua đời"))),
    "structure": ("Tín hữu", "Cơ cấu tín hữu", "", (("yes","Đã Báp-têm"),("no","Chưa Báp-têm"),("unknown","Chưa cập nhật"))),
    "marital": ("Tín hữu", "Tình trạng hôn nhân", "text", (("Độc thân","Độc thân"),("Đã kết hôn","Đã kết hôn"),("Ly hôn","Ly hôn"),("Góa","Góa bụa"))),
    "age": ("Tín hữu", "Độ tuổi", "range", (("0:12","Dưới 13 tuổi"),("13:17","13–17 tuổi"),("18:29","18–29 tuổi"),("30:39","30–39 tuổi"),("40:49","40–49 tuổi"),("50:59","50–59 tuổi"),("60:69","60–69 tuổi"),("70:","Từ 70 tuổi"))),
    "special": ("Tín hữu", "Hoàn cảnh đặc biệt", "mapped", (("elderly_alone","Người già neo đơn"),("hardship","Hoàn cảnh khó khăn"),("chronic_illness","Bệnh tật lâu ngày"))),
    "family": ("Tín hữu", "Hoàn cảnh gia đình", "", (("all","Cả nhà tin Chúa"),("mixed","Có người chưa tin Chúa"),("alone","Tin Chúa một mình"))),
    "faith": ("Tín hữu", "Tình trạng đức tin", "", (("believer","Tín hữu"),("new","Tân tín hữu"),("visitor","Thân hữu"))),
    "occupation": ("Danh bạ","Nghề nghiệp","", ()),
    "relation": ("Danh bạ","Quan hệ với người đại diện gia đình","mapped", (("wife","Vợ"),("husband","Chồng"),("child","Con"),("grandchild","Cháu"),("grandfather","Ông"),("grandmother","Bà"),("father","Cha"),("mother","Mẹ"),("other","Khác"))),
    "contact": ("Danh bạ","Hình thức liên hệ","", (("personal","Cá nhân"),("family","Gia đình"))),
    "roles": ("Danh bạ","Chức vụ","", ()),
    "missing": ("Danh bạ","Thông tin cần bổ sung","", tuple((x,y) for x,y in (("phone","Số điện thoại"),("email","Email"),("address","Địa chỉ"),("birth_date","Ngày sinh"),("baptism","Thông tin Báp-têm"),("gender","Giới tính"),("marital","Tình trạng hôn nhân"),("belief_date","Ngày tin Chúa"),("cp","Chi Phái")))),
    "quick": ("Danh bạ","Tiêu chí tra cứu nhanh","", (("birthday","Sinh nhật tháng này"),("new","Tân tín hữu"),("baptism","Chưa Báp-têm"),("senior","Tín hữu cao tuổi"),("department","Chưa tham gia ban ngành"),("phone","Thiếu số điện thoại"))),
    "event": ("Biến động","Loại biến động","event", (("prayer","Cầu nguyện tin Chúa"),("baptism","Báp-têm"),("baby","Dâng con"),("marriage","Thành hôn"),("in","Mới chuyển đến"),("pause","Ngưng sinh hoạt"),("transfer","Chuyển Hội Thánh"),("deceased","Về với Chúa"))),
    "period": ("Biến động","Khoảng thời gian tra cứu","", ()),
    "join": ("Biến động","Hình thức tiếp nhận","", ()),
    "pauseReason": ("Biến động","Lý do ngưng sinh hoạt","text", ()),
    "transferReason": ("Biến động","Lý do chuyển Hội Thánh","", (("move","Chuyển nơi ở"),("work","Chuyển công tác"),("family","Lý do gia đình"),("other","Khác"))),
    "church": ("Biến động","Hội Thánh chuyển đến / chuyển đi","", ()),
    "occasion": ("Biến động","Chương trình cầu nguyện tin Chúa","", (("sunday","Thờ phượng Chúa nhật"),("evangelism","Truyền giảng"),("visit","Thăm viếng"),("other","Khác"))),
    "venue": ("Biến động","Nơi tổ chức thành hôn","", (("church","Tại nhà thờ"),("home","Tại tư gia"),("other","Khác"))),
    "deathPlace": ("Biến động","Nơi qua đời","", (("home","Tại nhà"),("hospital","Bệnh viện"),("other","Khác"))),
    "babyRelation": ("Biến động","Quan hệ với chủ hộ khi dâng con","", (("child","Con"),("grandchild","Cháu"),("sibling","Em"))),
}

def can_manage(p):
    scope = Scope("church", p.tenant_id)
    return all(permission_tuple_exists(p, scope, action, field) for action,field in (
        ("org.view",""), ("org.update",""), ("person.view","identity"), ("person.view","state")))

def load(p):
    return Tenant.objects.values_list("member_catalogs", flat=True).get(pk=p.tenant_id)

def rows(config, key):
    defaults = [dict(id=value, value=value, label=label, enabled=True) for value,label in DEFINITIONS[key][3]]
    return config.get(key, defaults)

def choices(config, key, *, retain=None):
    result = [(row["value"],row["label"]) for row in rows(config,key)
              if row["enabled"] or row["value"] == retain]
    if retain and retain not in dict(result):
        result.append((retain,retain))
    return result

def groups(config):
    data = {}
    for key, (group,title,link,defaults) in DEFINITIONS.items():
        items = rows(config,key)
        data.setdefault(group,[]).append(dict(key=key,title=title,link=link,items=items,
            bases=defaults, count=sum(row["enabled"] for row in items)))
    return data

def change(config, data):
    key = data.get("catalog"); action = data.get("action")
    if key not in DEFINITIONS or action not in ("add","edit","toggle"):
        raise ValidationError("Danh mục hoặc thao tác không hợp lệ.")
    items = [dict(row) for row in rows(config,key)]
    before = [dict(row) for row in items]
    if action in ("add","edit"):
        label = data.get("label","").strip()
        if not label or len(label)>100 or any(ord(c)<32 for c in label):
            raise ValidationError("Tên tùy chọn phải có từ 1 đến 100 ký tự.")
        if any(row["label"].casefold()==label.casefold() and (action=="add" or row["id"]!=data.get("id")) for row in items):
            raise ValidationError("Tên tùy chọn đã tồn tại.")
    if action == "add":
        if len(items)>=100:
            raise ValidationError("Danh mục tối đa 100 tùy chọn.")
        _,_,link,defaults = DEFINITIONS[key]
        if link in ("state","mapped","event"):
            value=data.get("value")
            if value not in dict(defaults):
                raise ValidationError("Chọn ý nghĩa nghiệp vụ đã có.")
        elif link=="range":
            value=data.get("value","").strip()
            try:
                lo,hi=value.split(":")
                if not lo.isascii() or not lo.isdecimal() or (hi and (not hi.isascii() or not hi.isdecimal())) or not 0<=int(lo)<=150 or (hi and not int(lo)<=int(hi)<=150):
                    raise ValueError
                value=f"{int(lo)}:{int(hi) if hi else ''}"
            except (ValueError, TypeError):
                raise ValidationError("Nhập khoảng tuổi dạng 18:29 hoặc 70:.") from None
        else:
            value = label if link=="text" else uuid.uuid4().hex
        items.append(dict(id=uuid.uuid4().hex,value=value,label=label,enabled=True))
    else:
        row = next((row for row in items if row["id"]==data.get("id")),None)
        if row is None:
            raise ValidationError("Không tìm thấy tùy chọn.")
        if action=="edit":
            row["label"]=label
        else:
            row["enabled"]=not row["enabled"]
    return {**config,key:items}, before,items
