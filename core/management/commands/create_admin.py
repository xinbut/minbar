"""ينشئ (أو يحدّث) حساب المدير/المعلّم من متغيرات البيئة — مفيد وقت النشر.

    set ADMIN_EMAIL=you@gmail.com
    set ADMIN_PASSWORD=كلمة-مرور-قوية
    python manage.py create_admin
"""

import os

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from core.models import Profile


class Command(BaseCommand):
    help = "ينشئ حساب معلّم/مدير من ADMIN_EMAIL و ADMIN_PASSWORD."

    def handle(self, *args, **options):
        email = (os.environ.get("ADMIN_EMAIL") or "").strip().lower()
        password = os.environ.get("ADMIN_PASSWORD") or ""
        if not email or not password:
            self.stdout.write("ADMIN_EMAIL أو ADMIN_PASSWORD غير مضبوط — تم التخطي.")
            return
        if len(password) < 8:
            self.stdout.write("❌ ADMIN_PASSWORD قصيرة (8 أحرف على الأقل). تم التخطي.")
            return

        user, created = User.objects.get_or_create(
            username=email,
            defaults={"email": email, "first_name": "مدير المنصة"},
        )
        user.email = email
        user.is_staff = True
        user.is_superuser = True
        user.set_password(password)
        user.save()
        Profile.objects.update_or_create(
            user=user, defaults={"email_verified": True, "phone": ""}
        )
        self.stdout.write(
            f"{'تم إنشاء' if created else 'تم تحديث'} حساب المعلّم: {email} — ادخل من /admin/"
        )
