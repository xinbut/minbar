import re

from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User

from .models import Profile

PHONE_RE = re.compile(r"^\+?\d{9,15}$")


def normalize_phone(value):
    cleaned = re.sub(r"[\s\-\(\)\.]", "", value or "")
    return cleaned


class SignUpForm(forms.Form):
    first_name = forms.CharField(
        label="الاسم بالكامل",
        max_length=120,
        widget=forms.TextInput(attrs={"placeholder": "مثال: عبدالله محمود"}),
    )
    email = forms.EmailField(
        label="البريد الإلكتروني",
        widget=forms.EmailInput(attrs={"placeholder": "you@gmail.com", "autocomplete": "email"}),
        help_text="هيكون ده اسم الدخول بتاعك، وعليه هيوصلك كود التأكيد.",
    )
    phone = forms.CharField(
        label="رقم هاتف للتواصل",
        max_length=20,
        widget=forms.TextInput(attrs={"placeholder": "01xxxxxxxxx", "inputmode": "tel"}),
        help_text="مثال: 01012345678 أو ‎+201012345678 — للتواصل معاك لو احتجنا.",
    )
    password1 = forms.CharField(
        label="كلمة المرور",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text="8 أحرف على الأقل، وليست أرقامًا فقط.",
    )
    password2 = forms.CharField(
        label="تأكيد كلمة المرور",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def clean_first_name(self):
        name = (self.cleaned_data.get("first_name") or "").strip()
        if len(name) < 3:
            raise forms.ValidationError("اكتب الاسم بالكامل.")
        return name

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if User.objects.filter(email__iexact=email).exists() or User.objects.filter(
            username__iexact=email
        ).exists():
            raise forms.ValidationError("هذا البريد مسجّل بالفعل. جرّب تسجيل الدخول.")
        return email

    def clean_phone(self):
        phone = normalize_phone(self.cleaned_data.get("phone"))
        if not PHONE_RE.match(phone):
            raise forms.ValidationError("رقم الهاتف غير صحيح. اكتبه أرقامًا فقط مع مفتاح الدولة إن أردت.")
        return phone

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("password1")
        password2 = cleaned.get("password2")
        if password1 and password2 and password1 != password2:
            self.add_error("password2", "كلمتا المرور غير متطابقتين.")
        if password1:
            try:
                password_validation.validate_password(password1)
            except forms.ValidationError as error:
                self.add_error("password1", error)
        return cleaned

    def save(self):
        email = self.cleaned_data["email"]
        user = User.objects.create_user(
            username=email,
            email=email,
            password=self.cleaned_data["password1"],
            first_name=self.cleaned_data["first_name"],
        )
        Profile.objects.create(user=user, phone=self.cleaned_data["phone"], email_verified=False)
        return user


class LoginForm(AuthenticationForm):
    username = forms.CharField(
        label="البريد الإلكتروني",
        widget=forms.TextInput(attrs={"autofocus": True, "autocomplete": "username", "placeholder": "you@gmail.com"}),
    )
    password = forms.CharField(
        label="كلمة المرور", widget=forms.PasswordInput(attrs={"autocomplete": "current-password"})
    )

    def clean(self):
        identifier = (self.cleaned_data.get("username") or "").strip()
        if identifier:
            user = User.objects.filter(email__iexact=identifier).first()
            if user is None:
                user = User.objects.filter(username__iexact=identifier).first()
            if user is not None:
                self.cleaned_data["username"] = user.username
        return super().clean()


class VerifyCodeForm(forms.Form):
    code = forms.CharField(
        label="كود التأكيد",
        max_length=6,
        min_length=6,
        widget=forms.TextInput(
            attrs={
                "inputmode": "numeric",
                "autocomplete": "one-time-code",
                "placeholder": "000000",
                "class": "code-input",
                "dir": "ltr",
            }
        ),
        error_messages={"min_length": "الكود 6 أرقام.", "max_length": "الكود 6 أرقام."},
    )

    def clean_code(self):
        code = (self.cleaned_data.get("code") or "").strip()
        if not code.isdigit():
            raise forms.ValidationError("الكود أرقام فقط.")
        return code


class PasswordResetRequestForm(forms.Form):
    email = forms.EmailField(
        label="البريد الإلكتروني",
        widget=forms.EmailInput(
            attrs={"placeholder": "you@gmail.com", "autocomplete": "email", "autofocus": True}
        ),
        help_text="اكتب البريد اللي سجلت بيه، وهنبعتلك كود عليه.",
    )


class SetPasswordForm(forms.Form):
    password1 = forms.CharField(
        label="كلمة المرور الجديدة",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text="8 أحرف على الأقل، وليست أرقامًا فقط.",
    )
    password2 = forms.CharField(
        label="تأكيد كلمة المرور الجديدة",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("password1")
        password2 = cleaned.get("password2")
        if password1 and password2 and password1 != password2:
            self.add_error("password2", "كلمتا المرور غير متطابقتين.")
        if password1:
            try:
                password_validation.validate_password(password1)
            except forms.ValidationError as error:
                self.add_error("password1", error)
        return cleaned
