"""إرسال البريد عبر واجهة HTTPS بدل SMTP.

ليه؟ لأن Render في الخطة المجانية بيمنع الاتصال بمنافذ SMTP (25/465/587).
فبنبعت عبر API على 443: Brevo أو Resend. اختَر المزوّد بمتغير EMAIL_API_PROVIDER،
وحط المفتاح في EMAIL_API_KEY.
"""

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
    """Brevo / Resend عبر HTTPS (منفذ 443)."""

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

    def send_messages(self, email_messages):
        if not email_messages:
            return 0
        if not getattr(settings, "EMAIL_API_KEY", ""):
            raise EmailApiError("EMAIL_API_KEY غير مضبوط، فمش هنعرف نبعت بريد.")
        provider = (getattr(settings, "EMAIL_API_PROVIDER", "") or "brevo").lower()
        sent = 0
        for message in email_messages:
            url, headers, data = self._payload(message, provider)
            self._post(url, headers, data)
            sent += 1
        return sent
