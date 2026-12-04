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
