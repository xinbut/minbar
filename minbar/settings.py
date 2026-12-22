import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# على الاستضافة (Render) بيبقى فيه متغيّر PORT، وده اللي بنعرف بيه إننا في الإنتاج.
ON_SERVER = bool(os.environ.get("PORT")) or os.environ.get("RENDER") == "true"

DEBUG = os.environ.get("DEBUG", "0" if ON_SERVER else "1") == "1"

SECRET_KEY = os.environ.get("SECRET_KEY", "")
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "django-insecure-minbar-dev-key-change-me-in-production"
    else:
        # مفتاح مؤقت عشان الموقع يشتغل، بس الجلسات بتتلخبط مع كل تشغيل.
        from django.core.management.utils import get_random_secret_key

        SECRET_KEY = get_random_secret_key()
        print("[minbar] تحذير: SECRET_KEY غير مضبوط — استخدم مفتاحًا ثابتًا في متغيرات البيئة.")

ALLOWED_HOSTS = [h.strip() for h in os.environ.get("ALLOWED_HOSTS", "*").split(",") if h.strip()]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "core",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "core.middleware.RequireEmailVerificationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "minbar.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "minbar.wsgi.application"

DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
if DATABASE_URL:
    import urllib.parse as _urlparse

    _db = _urlparse.urlparse(DATABASE_URL)
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": (_db.path or "").lstrip("/"),
            "USER": _db.username or "",
            "PASSWORD": _db.password or "",
            "HOST": _db.hostname or "",
            "PORT": str(_db.port or 5432),
            "CONN_MAX_AGE": 600,
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "ar"
TIME_ZONE = "Africa/Cairo"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---- البريد الإلكتروني (أكواد تأكيد الحساب) ----
# بدون EMAIL_HOST يُطبع الكود في نافذة التشغيل (مناسب للتجربة على جهازك).
# مع Gmail: EMAIL_HOST=smtp.gmail.com و EMAIL_PORT=587 و EMAIL_HOST_USER=بريدك
# و EMAIL_HOST_PASSWORD=كلمة مرور التطبيق (App Password) من إعدادات جوجل.
# بديل SMTP على الاستضافة المجانية: إرسال عبر HTTPS (Brevo أو Resend)
EMAIL_API_PROVIDER = os.environ.get("EMAIL_API_PROVIDER", "brevo")
EMAIL_API_KEY = os.environ.get("EMAIL_API_KEY", "")

EMAIL_BACKEND = os.environ.get("EMAIL_BACKEND", "")
if not EMAIL_BACKEND and EMAIL_API_KEY:
    EMAIL_BACKEND = "core.email_backends.HttpApiEmailBackend"
EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
# SSL (منفذ 465) أو STARTTLS (منفذ 587). لو SSL شغال، TLS بيتوقف تلقائيًا.
EMAIL_USE_SSL = os.environ.get("EMAIL_USE_SSL", "0") == "1"
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "1") == "1" and not EMAIL_USE_SSL
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "465" if EMAIL_USE_SSL else "587"))
EMAIL_TIMEOUT = 15
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "منبر <no-reply@minbar.local>")
if not EMAIL_BACKEND:
    EMAIL_BACKEND = (
        "django.core.mail.backends.smtp.EmailBackend"
        if EMAIL_HOST
        else "django.core.mail.backends.console.EmailBackend"
    )

LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = "/dashboard/"
LOGOUT_REDIRECT_URL = "/"

_default_origins = [
    "https://*.onrender.com",
    "https://*.up.railway.app",
    "https://*.pythonanywhere.com",
]
CSRF_TRUSTED_ORIGINS = [
    o.strip()
    for o in os.environ.get("CSRF_TRUSTED_ORIGINS", ",".join(_default_origins)).split(",")
    if o.strip()
]

# على الاستضافة: HTTPS خلف بروكسي
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 0  # ارفعها بعد ما تستقر على دومين ثابت
    X_FRAME_OPTIONS = "DENY"
