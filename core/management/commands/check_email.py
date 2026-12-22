"""فحص إعدادات البريد: الاتصال، تسجيل الدخول، وإرسال رسالة تجريبية.

    python manage.py check_email
    python manage.py check_email --port 465 --ssl
    python manage.py check_email --to you@gmail.com
"""

import smtplib
import socket
import ssl

from django.conf import settings
from django.core.mail import EmailMessage, get_connection
from django.core.management.base import BaseCommand


def line(ok, text):
    return f"{'✅' if ok else '❌'} {text}"


class Command(BaseCommand):
    help = "يتأكد من إعدادات البريد (SMTP) ويقول بالعربي إيه المشكلة بالظبط."

    def add_arguments(self, parser):
        parser.add_argument("--host", default=None, help="اسم سيرفر البريد (افتراضيًا من الإعدادات)")
        parser.add_argument("--port", type=int, default=None, help="المنفذ (587 أو 465)")
        parser.add_argument("--ssl", action="store_true", help="استخدم SSL مباشر (منفذ 465)")
        parser.add_argument("--no-tls", action="store_true", help="بدون STARTTLS")
        parser.add_argument("--to", default=None, help="ابعت رسالة تجريبية على العنوان ده")

    def handle(self, *args, **options):
        host = options["host"] or settings.EMAIL_HOST
        use_ssl = options["ssl"] or settings.EMAIL_USE_SSL
        use_tls = (not use_ssl) and (not options["no_tls"]) and settings.EMAIL_USE_TLS
        port = options["port"] or (465 if use_ssl else (settings.EMAIL_PORT or 587))
        user = settings.EMAIL_HOST_USER
        password = settings.EMAIL_HOST_PASSWORD
        sender = settings.DEFAULT_FROM_EMAIL

        self.stdout.write("")
        self.stdout.write("— فحص إعدادات البريد —")
        self.stdout.write(f"السيرفر: {host or '(غير مضبوط)'}")
        self.stdout.write(f"المنفذ: {port}  |  التشفير: {'SSL' if use_ssl else ('STARTTLS' if use_tls else 'بدون')}")
        self.stdout.write(f"المستخدم: {user or '(غير مضبوط)'}")
        self.stdout.write(f"كلمة المرور: {'موجودة ✅' if password else 'غير مضبوطة ❌'}")
        self.stdout.write(f"المرسل (From): {sender}")
        self.stdout.write(f"الباك-إند: {settings.EMAIL_BACKEND}")
        self.stdout.write("")

        if not host or not user or not password:
            self.stdout.write(line(False, "الإعدادات ناقصة: لازم EMAIL_HOST و EMAIL_HOST_USER و EMAIL_HOST_PASSWORD."))
            self.stdout.write("   في CMD على ويندوز:")
            self.stdout.write('   set EMAIL_HOST=smtp.gmail.com')
            self.stdout.write('   set EMAIL_HOST_USER=yourname@gmail.com')
            self.stdout.write('   set EMAIL_HOST_PASSWORD=app-password-16-chars')
            return

        # 1) الاتصال
        server = None
        auth_used = True
        try:
            if use_ssl:
                server = smtplib.SMTP_SSL(host, port, timeout=20, context=ssl.create_default_context())
            else:
                server = smtplib.SMTP(host, port, timeout=20)
                server.ehlo()
                if use_tls:
                    server.starttls(context=ssl.create_default_context())
                    server.ehlo()
            self.stdout.write(line(True, f"تم الاتصال بـ {host}:{port}"))
        except smtplib.SMTPServerDisconnected as error:
            self.stdout.write(line(False, f"السيرفر قطع الاتصال فجأة: {error}"))
            self.stdout.write("   أشهر سبب: برنامج الحماية (Antivirus) أو الشبكة بتعترض اتصال المنفذ 587.")
            self.stdout.write("   الحل: جرّب منفذ 465 مع SSL:")
            self.stdout.write("   python manage.py check_email --port 465 --ssl")
            return
        except (socket.timeout, TimeoutError):
            self.stdout.write(line(False, "انتهت مدة الانتظار: الشبكة بطيئة أو المنفذ مقفول."))
            self.stdout.write("   جرّب منفذ 465 مع SSL، أو شبكة/واي فاي تانية.")
            return
        except (socket.gaierror,) as error:
            self.stdout.write(line(False, f"اسم السيرفر غير معروف (DNS): {error}"))
            self.stdout.write("   اتأكد إن مفيش مسافة زيادة في EMAIL_HOST وإن الإنترنت شغال.")
            return
        except smtplib.SMTPNotSupportedError as error:
            self.stdout.write(line(False, f"السيرفر مش بيدعم نوع التشفير المطلوب: {error}"))
            if use_ssl:
                self.stdout.write("   معناها المنفذ ده مش SSL. جرّب: python manage.py check_email --port 587")
            else:
                self.stdout.write("   لو بتستخدم منفذ 465 لازم تضيف --ssl، ولو 587 شيل --no-tls.")
            return
        except ssl.SSLError as error:
            self.stdout.write(line(False, f"مشكلة في شهادة/تشفير SSL: {error}"))
            self.stdout.write("   لو على 587 جرّب --no-tls، ولو على 465 اتأكد إن --ssl مظبوط.")
            return
        except ConnectionRefusedError:
            self.stdout.write(line(False, f"المنفذ {port} مرفوض (مفيش خدمة بتسمع عليه)."))
            self.stdout.write("   جرّب 465 مع --ssl أو 587 من غير --ssl.")
            return
        except OSError as error:
            self.stdout.write(line(False, f"فشل الاتصال: {error}"))
            self.stdout.write("   غالبًا الجدار الناري أو مقدم الإنترنت بيمنع المنفذ. جرّب --port 465 --ssl.")
            return

        # 2) تسجيل الدخول
        try:
            server.login(user, password)
            self.stdout.write(line(True, "تم تسجيل الدخول (اسم المستخدم وكلمة المرور صح)."))
        except smtplib.SMTPAuthenticationError as error:
            code = error.smtp_code
            self.stdout.write(line(False, f"البريد رفض تسجيل الدخول (كود {code})."))
            if code == 535:
                self.stdout.write("   معناها كلمة المرور غلط: لازم «كلمة مرور التطبيق» (16 حرف) مش كلمة مرور حسابك.")
                self.stdout.write("   واتأكد إن «التحقق بخطوتين» مفعّل في حساب جوجل، وبعدها اعمل App Password جديدة.")
            else:
                self.stdout.write(f"   تفاصيل السيرفر: {error}")
            return
        except smtplib.SMTPNotSupportedError:
            auth_used = False
            self.stdout.write(line(True, "السيرفر مش بيطلب تسجيل دخول (طبيعي في سيرفر تجريبي محلي)."))
        except smtplib.SMTPException as error:
            self.stdout.write(line(False, f"مشكلة في تسجيل الدخول: {error}"))
            return
        finally:
            pass

        # 3) إرسال رسالة تجريبية
        target = options["to"]
        if target:
            try:
                connection = get_connection(
                    backend="django.core.mail.backends.smtp.EmailBackend",
                    host=host,
                    port=port,
                    username=user if auth_used else "",
                    password=password if auth_used else "",
                    use_tls=use_tls,
                    use_ssl=use_ssl,
                    fail_silently=False,
                    timeout=20,
                )
                EmailMessage(
                    "منبر — رسالة تجريبية",
                    "لو وصلتك الرسالة دي، إعدادات البريد شغالة والكودات هتوصل للطلاب.",
                    sender,
                    [target],
                    connection=connection,
                ).send()
                self.stdout.write(line(True, f"تم إرسال رسالة تجريبية إلى {target}."))
                self.stdout.write("   لو مش لاقيها، بص في «الرسائل غير المرغوب فيها» (Spam).")
            except Exception as error:  # noqa: BLE001
                self.stdout.write(line(False, f"فشل إرسال الرسالة التجريبية: {error}"))
        else:
            self.stdout.write("ℹ️  لو عايز نتأكد من الإرسال كمان: python manage.py check_email --to بريدك@gmail.com")

        try:
            server.quit()
        except Exception:  # noqa: BLE001
            pass

        self.stdout.write("")
        self.stdout.write(line(True, "الفحص خلص. لو كل السطور فوق ✅ فالإعدادات سليمة."))
