"""إرسال أكواد التحقق على البريد الإلكتروني."""

import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core.mail import send_mail
from django.utils import timezone

from .models import VerificationCode


def generate_code():
    return f"{secrets.randbelow(1_000_000):06d}"


def _message(user, code, purpose):
    if purpose == VerificationCode.PURPOSE_RESET:
        subject = "منبر — كود استعادة كلمة المرور"
        intro = "وصلنا طلب لاستعادة كلمة المرور على حسابك في منصة منبر. كود الاستعادة:"
    else:
        subject = "منبر — كود تأكيد البريد الإلكتروني"
        intro = "كود تأكيد بريدك الإلكتروني في منصة منبر:"
    body = (
        f"أهلاً {user.first_name or user.email},\n\n"
        f"{intro}\n\n"
        f"    {code}\n\n"
        f"الكود صالح {VerificationCode.TTL_MINUTES} دقائق، ويُستخدم مرة واحدة فقط.\n"
        "لو لم تطلب هذا الكود، تجاهل الرسالة.\n\n"
        "— منبر\n"
    )
    return subject, body


def send_code(user, code, purpose=VerificationCode.PURPOSE_VERIFY):
    subject, body = _message(user, code, purpose)
    send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=False)


def issue_code(user, purpose=VerificationCode.PURPOSE_VERIFY):
    """ينشئ كودًا جديدًا ويبعته على بريد المستخدم، ويرجعه."""
    code = generate_code()
    VerificationCode.objects.create(
        user=user,
        code_hash=make_password(code),
        purpose=purpose,
        expires_at=timezone.now() + timedelta(minutes=VerificationCode.TTL_MINUTES),
    )
    send_code(user, code, purpose)
    return code


def check_code(user, raw, purpose=VerificationCode.PURPOSE_VERIFY):
    """(صح؟, رسالة للمستخدم)."""
    latest = VerificationCode.latest_for(user, purpose)
    if latest is None:
        return False, "لا يوجد كود فعّال. اطلب كودًا جديدًا."
    if not latest.usable:
        return False, "انتهت صلاحية الكود أو استُخدم بالفعل. اطلب كودًا جديدًا."

    latest.attempts += 1
    ok = check_password((raw or "").strip(), latest.code_hash)
    if ok:
        latest.consumed_at = timezone.now()
    latest.save(update_fields=["attempts", "consumed_at"])

    if ok:
        return True, ""
    left = VerificationCode.MAX_ATTEMPTS - latest.attempts
    if left <= 0:
        return False, "انتهى عدد المحاولات لهذا الكود. اطلب كودًا جديدًا."
    return False, f"الكود غير صحيح. باقي لك {left} محاولة."
