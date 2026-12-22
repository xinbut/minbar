"""إرسال البريد عبر واجهة HTTPS بدل SMTP.

ليه؟ لأن Render في الخطة المجانية بيمنع الاتصال بمنافذ SMTP (25/465/587).
فبنبعت عبر API على 443: Brevo أو Resend أو Mailjet.

اختَر المزوّد بمتغير EMAIL_API_PROVIDER، وحط المفتاح في EMAIL_API_KEY:

- brevo   : EMAIL_API_KEY = xkeysib-...                       (Settings ← SMTP & API ← API Keys)
- resend  : EMAIL_API_KEY = re_...                            (resend.com ← API Keys)
- mailjet : EMAIL_API_KEY = <API Key>:<Secret Key>             (Mailjet ← Account Settings ← REST API)

ملحوظة: في mailjet لازم يكون الـ From (DEFAULT_FROM_EMAIL) عنوان متأكَّد في
"Senders & Domains" في حساب Mailjet.
"""

import base64
import json
import urllib.error
import urllib.request
from email.utils import parseaddr

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend


class EmailApiError(Exception):
    pass


def _split_from(value):
    name, address = parseaddr(value or "")
    return (name or "منبر"), (address or value)


class HttpApiEmailBackend(BaseEmailBackend):
    """Brevo / Resend / Mailjet عبر HTTPS (منفذ 443)."""

    timeout = 20

    def _payload(self, message, provider):
        name, address = _split_from(message.from_email or settings.DEFAULT_FROM_EMAIL)
        recipients = list(message.to or [])
        body_text = message.body or ""
        if provider == "resend":
            data = {
                "from": f"{name} <{address}>",
                "to": recipients,
                "subject": message.subject,
                "text": body_text,
            }
            url = "https://api.resend.com/emails"
            headers = {"Authorization": f"Bearer {settings.EMAIL_API_KEY}"}
        elif provider == "mailjet":
            public_key, _, secret_key = (settings.EMAIL_API_KEY or "").partition(":")
            if not public_key or not secret_key:
                raise EmailApiError(
                    "مفتاح Mailjet لازم يكون بالشكل: API_KEY:SECRET_KEY "
                    "(الاتنين من Account Settings ← REST API)."
                )
            token = base64.b64encode(f"{public_key}:{secret_key}".encode("utf-8")).decode("ascii")
            data = {
                "Messages": [
                    {
                        "From": {"Email": address, "Name": name},
                        "To": [{"Email": r} for r in recipients],
                        "Subject": message.subject,
                        "TextPart": body_text,
                    }
                ]
            }
            url = "https://api.mailjet.com/v3.1/send"
            headers = {"Authorization": f"Basic {token}"}
        else:  # brevo (الافتراضي)
            data = {
                "sender": {"email": address, "name": name},
                "to": [{"email": r} for r in recipients],
                "subject": message.subject,
                "textContent": body_text,
            }
            url = "https://api.brevo.com/v3/smtp/email"
            headers = {"api-key": settings.EMAIL_API_KEY}
        return url, headers, data

    def _post(self, url, headers, data):
        request = urllib.request.Request(
            url,
            data=json.dumps(data).encode("utf-8"),
            headers={"Content-Type": "application/json", "Accept": "application/json", **headers},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return response.status, response.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", "replace")[:300]
            raise EmailApiError(f"خدمة البريد رفضت الطلب (HTTP {error.code}): {detail}") from error
        except urllib.error.URLError as error:
            raise EmailApiError(f"تعذّر الوصول لخدمة البريد: {error.reason}") from error

    def _check_mailjet(self, body):
        """Mailjet بيرجّع 200 حتى لو الرسالة اترفضت، فبنقرا الرد بنفسنا."""
        try:
            payload = json.loads(body or "{}")
        except ValueError:
            return
        for item in payload.get("Messages") or []:
            if str(item.get("Status") or "").lower() != "success":
                reason = item.get("ErrorMessage") or item.get("StatusCode") or item
                raise EmailApiError(f"Mailjet رفض الرسالة: {str(reason)[:200]}")

    def send_messages(self, email_messages):
        if not email_messages:
            return 0
        if not getattr(settings, "EMAIL_API_KEY", ""):
            raise EmailApiError("EMAIL_API_KEY غير مضبوط، فمش هنعرف نبعت بريد.")
        provider = (getattr(settings, "EMAIL_API_PROVIDER", "") or "brevo").lower()
        sent = 0
        for message in email_messages:
            url, headers, data = self._payload(message, provider)
            _, body = self._post(url, headers, data)
            if provider == "mailjet":
                self._check_mailjet(body)
            sent += 1
        return sent
