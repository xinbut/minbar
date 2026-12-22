"""منع استخدام المنصة قبل تأكيد البريد الإلكتروني."""

from django.shortcuts import redirect
from django.urls import reverse

from .models import Profile

# مسارات مسموحة قبل التأكيد: صفحة الكود نفسها، الخروج، الدخول، التسجيل، الملفات الثابتة، الأدمن.
ALLOWED_PREFIXES = (
    "/verify/",
    "/logout/",
    "/login/",
    "/signup/",
    "/static/",
    "/media/",
    "/admin/",
    "/__demo-login/",
)


class RequireEmailVerificationMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated and not user.is_staff:
            path = request.path
            if not path.startswith(ALLOWED_PREFIXES):
                profile = Profile.objects.filter(user=user).only("email_verified").first()
                if profile is None or not profile.email_verified:
                    url = reverse("core:verify_email")
                    if path not in ("/", ""):
                        url = f"{url}?next={path}"
                    return redirect(url)
        return self.get_response(request)
