from django import forms


class RegistrationForm(forms.Form):
    church = forms.CharField(label="Tên Hội Thánh")
    address = forms.CharField(label="Địa chỉ Hội Thánh")
    name = forms.CharField(label="Họ và tên")
    email = forms.EmailField(label="Email")
    phone = forms.CharField(label="Điện thoại (không bắt buộc)", required=False)
    password = forms.CharField(label="Mật khẩu", min_length=12, max_length=128, strip=False,
                               widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))


class LoginForm(forms.Form):
    email = forms.EmailField(label="Email")
    password = forms.CharField(label="Mật khẩu", max_length=128, strip=False,
                               widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}))


class TokenForm(forms.Form):
    token = forms.CharField(label="Mã xác minh", min_length=43, max_length=43, strip=True, widget=forms.PasswordInput(attrs={"autocomplete": "one-time-code"}))


class FactorForm(forms.Form):
    code = forms.CharField(label="Mã xác thực hoặc mã khôi phục", max_length=32, widget=forms.PasswordInput(attrs={"autocomplete": "one-time-code"}))

class ResetRequestForm(forms.Form):
    email = forms.EmailField(label="Email")


class NewPasswordForm(forms.Form):
    token = forms.CharField(label="Mã đặt lại mật khẩu", min_length=43, max_length=43,
                            widget=forms.PasswordInput(attrs={"autocomplete": "one-time-code"}))
    password = forms.CharField(label="Mật khẩu mới", min_length=12, max_length=128, strip=False,
                               widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    confirm_password = forms.CharField(label="Nhập lại mật khẩu mới", max_length=128, strip=False,
                                       widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def clean(self):
        data = super().clean()
        if data.get("password") != data.get("confirm_password"):
            self.add_error("confirm_password", "Mật khẩu xác nhận không khớp.")
        return data


class ProfileForm(forms.Form):
    display_name = forms.CharField(label="Họ và tên", max_length=200)
    phone = forms.CharField(label="Điện thoại", max_length=50, required=False)


class ChangePasswordForm(forms.Form):
    current_password = forms.CharField(label="Mật khẩu hiện tại", max_length=128, strip=False,
                                      widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}))
    password = forms.CharField(label="Mật khẩu mới", min_length=12, max_length=128, strip=False,
                               widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    confirm_password = forms.CharField(label="Nhập lại mật khẩu mới", max_length=128, strip=False,
                                       widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def clean(self):
        data = super().clean()
        if data.get("password") != data.get("confirm_password"):
            self.add_error("confirm_password", "Mật khẩu xác nhận không khớp.")
        return data

class ExistingGrantForm(forms.Form):
    member_id = forms.ChoiceField(label="Tài khoản hiện có")
    group_id = forms.ChoiceField(label="Nhóm quyền")
    scope = forms.ChoiceField(label="Phạm vi thực tế", required=False)
    expires_at = forms.DateTimeField(label="Hạn dùng (không bắt buộc)", required=False,
                                     widget=forms.DateTimeInput(attrs={"type": "datetime-local"}))
    reason = forms.CharField(label="Ghi chú nhiệm vụ", required=False, max_length=500)

    def __init__(self, *args, members=(), groups=(), scopes=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["member_id"].choices = members
        self.fields["group_id"].choices = groups
        self.fields["scope"].choices = scopes


class RevokeGrantForm(forms.Form):
    reason = forms.CharField(label="Lý do thu hồi", max_length=500, widget=forms.Textarea)

class InviteForm(forms.Form):
    email = forms.EmailField(label="Email người được mời")
    group_id = forms.ChoiceField(label="Nhóm quyền")
    scope = forms.ChoiceField(label="Phạm vi thực tế", required=False)
    grant_expires_at = forms.DateTimeField(label="Hạn quyền (không bắt buộc)", required=False, widget=forms.DateTimeInput(attrs={"type": "datetime-local"}))

    def __init__(self, *args, groups=(), scopes=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["group_id"].choices = groups
        self.fields["scope"].choices = scopes


class AcceptInviteForm(forms.Form):
    confirm_transfer = forms.BooleanField(label="Tôi xác nhận chuyển sang Hội Thánh mời, thu hồi toàn bộ quyền ở Hội Thánh cũ và đăng nhập lại", required=False)
    token = forms.CharField(label="Mã lời mời", min_length=43, max_length=43,
                            widget=forms.PasswordInput(attrs={"autocomplete": "one-time-code"}))
    name = forms.CharField(label="Họ tên (tài khoản mới)", max_length=200, required=False)
    password = forms.CharField(label="Mật khẩu (tài khoản mới)", min_length=12, max_length=128,
                               required=False, strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    confirm_password = forms.CharField(label="Nhập lại mật khẩu (tài khoản mới)", max_length=128,
                                      required=False, strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def clean(self):
        data = super().clean()
        if data.get("password") != data.get("confirm_password"):
            self.add_error("confirm_password", "Mật khẩu xác nhận không khớp.")
        return data

ADMIN_LABELS = {
    "access.view": "Xem phân quyền", "access.invite": "Mời người dùng",
    "access.grant": "Cấp quyền", "access.edit": "Sửa quyền",
    "access.revoke": "Thu hồi quyền", "access.transfer": "Chuyển giao",
    "access.group": "Thiết lập nhóm quyền",
}


class GroupForm(forms.Form):
    name = forms.CharField(label="Tên nhóm quyền", max_length=200)
    actions = forms.MultipleChoiceField(label="Quyền thao tác", widget=forms.CheckboxSelectMultiple, required=False)
    disable = forms.BooleanField(label="Ngừng nhóm quyền", required=False)
    reason = forms.CharField(label="Lý do thay đổi", required=False, max_length=500)

    def __init__(self, *args, allowed=(), creating=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["actions"].choices = [(code, label) for code, label in ADMIN_LABELS.items() if code in allowed]
        if creating:
            self.fields.pop("disable")
            self.fields.pop("reason")

class RegistrationReviewForm(forms.Form):
    approve = forms.BooleanField(label="Xác nhận đây là Hội Thánh mới hợp lệ", required=False)
    reason = forms.CharField(label="Lý do và kết quả xác minh", max_length=1000, widget=forms.Textarea)
    evidence_kind = forms.ChoiceField(label="Loại căn cứ", required=False, choices=[
        ("", "Chưa có"), ("appointment", "Văn bản bổ nhiệm/ủy quyền"),
        ("confirmation", "Xác nhận chính thức HT/giáo hội")])
    evidence_reference = forms.CharField(label="Tham chiếu căn cứ (không nhập CCCD hoặc nội dung giấy tờ)",
                                        max_length=500, required=False)
    independent_channel = forms.CharField(label="Kênh liên hệ độc lập đã đối chiếu", max_length=500, required=False)
    verified = forms.BooleanField(label="Đã xác minh căn cứ và thẩm quyền qua kênh độc lập", required=False)
    unresolved_dispute = forms.BooleanField(label="Còn tranh chấp chưa giải quyết", required=False)

class EditGrantForm(forms.Form):
    expires_at = forms.DateTimeField(label="Hạn dùng (bỏ trống nếu không hết hạn)", required=False,
                                     widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"))
    reason = forms.CharField(label="Lý do sửa quyền", max_length=500, widget=forms.Textarea)


class AccountReactivateForm(forms.Form):
    group_ids = forms.MultipleChoiceField(label="Nhóm quyền cấp mới sau rà soát", widget=forms.CheckboxSelectMultiple)
    reason = forms.CharField(label="Lý do kích hoạt lại", max_length=500, widget=forms.Textarea)

    def __init__(self, *args, groups=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["group_ids"].choices = groups

class BusinessGroupForm(forms.Form):
    name = forms.CharField(label="Tên nhóm quyền", max_length=200)
    scope_kind = forms.ChoiceField(label="Loại phạm vi", choices=[("church", "Hội Thánh"), ("unit", "Đơn vị"), ("fund", "Quỹ")])
    permissions = forms.MultipleChoiceField(label="Thao tác và trường", widget=forms.CheckboxSelectMultiple)

    def __init__(self, *args, **kwargs):
        from tenancy.business_permissions import CATALOG
        super().__init__(*args, **kwargs)
        self.fields["permissions"].choices = [(action + ":" + field, action + (" — " + field if field else ""))
            for action, (_, fields) in CATALOG.items() for field in fields]

class BusinessGroupEditForm(BusinessGroupForm):
    disable = forms.BooleanField(label="Ngừng nhóm quyền", required=False)
    reason = forms.CharField(label="Lý do thay đổi", max_length=500)

    def __init__(self, *args, scope_kind, **kwargs):
        from tenancy.business_permissions import CATALOG
        super().__init__(*args, **kwargs)
        self.fields.pop("scope_kind")
        self.fields["permissions"].required = False
        self.fields["permissions"].choices = [(action + ":" + field, action + (" — " + field if field else ""))
            for action, (scopes, fields) in CATALOG.items() if scope_kind in scopes for field in fields]

class RecoveryReviewForm(forms.Form):
    email = forms.EmailField(label="Email tài khoản quản trị bị ảnh hưởng hoặc người nhận quyền")
    operation = forms.ChoiceField(label="Thao tác", choices=[("block", "Chặn quản trị bị ảnh hưởng"), ("restore", "Cấp lại quyền quản trị khi không còn người đủ điều kiện"),
        ("onboard", "Mời người nhận mới xác minh email và thiết lập 2FA")])
    reason = forms.CharField(label="Lý do và kết quả xác minh", max_length=1000, widget=forms.Textarea)
    evidence_kind = forms.ChoiceField(label="Loại căn cứ", choices=[("appointment", "Văn bản bổ nhiệm/ủy quyền"), ("confirmation", "Xác nhận HT/giáo hội")])
    evidence_reference = forms.CharField(label="Tham chiếu căn cứ tối thiểu", max_length=500)
    independent_channel = forms.CharField(label="Kênh liên hệ độc lập đã đối chiếu", max_length=500)
    verified = forms.BooleanField(label="Đã xác minh email, thẩm quyền và căn cứ qua kênh độc lập")
    unresolved_dispute = forms.BooleanField(label="Còn tranh chấp chưa giải quyết", required=False)
    hold = forms.BooleanField(label="Cần giữ chứng cứ do vụ việc đang được xử lý", required=False)


class AccessAuditFilterForm(forms.Form):
    action = forms.CharField(label="Mã thao tác", max_length=100, required=False)
    actor_id = forms.IntegerField(label="Mã người thực hiện", min_value=1, max_value=2**63 - 1, required=False)
    object_kind = forms.CharField(label="Loại đối tượng", max_length=100, required=False)
    object_id = forms.CharField(label="Mã đối tượng", max_length=100, required=False)
    result = forms.ChoiceField(label="Kết quả", required=False,
        choices=[("", "Tất cả"), ("success", "Thành công"), ("failed", "Thất bại"), ("denied", "Từ chối")])
    date_from = forms.DateField(label="Từ ngày", required=False, widget=forms.DateInput(attrs={"type": "date"}))
    date_to = forms.DateField(label="Đến ngày", required=False, widget=forms.DateInput(attrs={"type": "date"}))

    def clean(self):
        data = super().clean()
        if data.get("date_from") and data.get("date_to") and data["date_from"] > data["date_to"]:
            raise forms.ValidationError("Từ ngày phải không sau đến ngày.")
        return data


class RecoveryEnrollmentForm(forms.Form):
    token = forms.CharField(label="Mã lời mời khôi phục", min_length=43, max_length=43,
        widget=forms.PasswordInput(attrs={"autocomplete": "one-time-code"}))
    name = forms.CharField(label="Họ và tên", max_length=200)
    password = forms.CharField(label="Mật khẩu mới", min_length=12, max_length=128, strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    confirm_password = forms.CharField(label="Nhập lại mật khẩu", max_length=128, strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def clean(self):
        data = super().clean()
        if data.get("password") != data.get("confirm_password"):
            self.add_error("confirm_password", "Mật khẩu xác nhận không khớp.")
        return data


class EvidenceUploadForm(forms.Form):
    attachment = forms.FileField(label="Ảnh căn cứ PNG/JPEG (tối đa 10 MiB)",
        widget=forms.ClearableFileInput(attrs={"accept": "image/png,image/jpeg"}))


class EvidenceDispositionForm(forms.Form):
    operation = forms.ChoiceField(label="Thao tác", choices=[("hold", "Giữ chứng cứ"),
        ("release", "Bỏ giữ sau rà soát"), ("close", "Xác nhận đóng hồ sơ")])
    reason = forms.CharField(label="Lý do và kết quả rà soát", max_length=500, widget=forms.Textarea)
    resolved = forms.BooleanField(label="Đã giải quyết tranh chấp và rà soát nghĩa vụ giữ chứng cứ", required=False)


class HandoverForm(forms.Form):
    successor_id = forms.TypedChoiceField(label="Người nhận đã được cấp quyền", coerce=int)
    reason = forms.CharField(label="Lý do chuyển giao", max_length=500, widget=forms.Textarea)

    def __init__(self, *args, members=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["successor_id"].choices = members
