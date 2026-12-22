# نشر منبر على الإنترنت (خطوة بخطوة)

الوقت المتوقع: 15–20 دقيقة. محتاج 3 حسابات مجانية: GitHub، Render، Brevo (لإرسال أكواد التأكيد).

---

## 1) ارفع المشروع على GitHub (بدون أوامر)

1. افتح **github.com** واعمل حساب، وبعدها من أعلى الصفحة اضغط **+** ← **New repository**.
2. اسم المستودع: `minbar` ← اختار **Public** ← اضغط **Create repository**.
3. في الصفحة اللي هتفتح، اضغط على الرابط **uploading an existing file**.
4. فك ضغط `minbar-platform.zip`، وافتح المجلد اللي طلع، وحدد كل الملفات اللي جواه
   (**Ctrl + A**) واسحبها لصفحة جيت هب.
   ⚠️ الملفات لازم تكون في الصفحة الأولى نفسها (يعني `manage.py` يبان في القائمة)،
   مش جوّه مجلد تاني.
5. انزل تحت الصفحة واضغط **Commit changes**.

---

## 2) حساب الإيميل (Brevo) — 3 دقايق

Render في الخطة المجانية **بيمنع إرسال البريد بـ SMTP**، فبنبعت عبر واجهة HTTPS.

1. افتح **brevo.com** ← **Sign up free**.
2. من القائمة: **Transactional** ← **Senders** ← **Add a sender** ← حط بريدك (نفس الجيميل اللي هتبعت منه)
   ← فعّل الرسالة اللي هتوصلك على بريدك.
3. من **Settings** (أو قائمة حسابك) ← **SMTP & API** ← تبويب **API Keys** ← **Create a new API key**
   ← انسخ المفتاح واحفظه (شكله `xkeysib-...`).

---

## 3) Render: نشر الموقع

1. افتح **render.com** ← **Get Started** ← **Sign in with GitHub**.
2. من لوحة التحكم: **New +** ← **Web Service**.
3. اختار المستودع `minbar` ← **Connect**.
4. املأ البيانات:
   - **Name**: `minbar`
   - **Region**: `Frankfurt (EU Central)`
   - **Branch**: `main`
   - **Language**: `Python 3`
   - **Build Command** (الصقها كما هي):
     ```
     pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate && python manage.py seed --content-only && python manage.py create_admin
     ```
   - **Start Command** (الصقها كما هي):
     ```
     gunicorn minbar.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 120
     ```
   - **Instance Type**: `Free`
5. انزل لـ **Environment Variables** واضغط **Add Environment Variable** وضيف السطور دي:

   | Key | Value |
   | --- | --- |
   | `DEBUG` | `0` |
   | `SECRET_KEY` | نص طويل عشوائي (40 حرف/رقم مثلًا) |
   | `ALLOWED_HOSTS` | `*` |
   | `ADMIN_EMAIL` | بريدك (هو حساب الدخول للوحة التحكم) |
   | `ADMIN_PASSWORD` | كلمة مرور قوية (8 أحرف على الأقل) |
   | `EMAIL_API_PROVIDER` | `brevo` |
   | `EMAIL_API_KEY` | المفتاح اللي نسخته من Brevo |
   | `DEFAULT_FROM_EMAIL` | `منبر <نفس بريدك>` |

6. اضغط **Deploy Web Service** واستنى لحد ما الحالة تبقى **Live**.

---

## 4) أول دخول

- الموقع: `https://minbar-xxxx.onrender.com`
- لوحة التحكم: `https://minbar-xxxx.onrender.com/admin/` ← ادخل بـ `ADMIN_EMAIL` و `ADMIN_PASSWORD`.
- من لوحة التحكم تضيف الدورات والدروس والأسئلة، وتشوف محاولات الطلاب وسجل المخالفات.

---

## حاجات لازم تعرفها قبل ما تنشره للناس

1. **البيانات على الخطة المجانية بتضيع.** Render المجاني بيمسح الملفات مع كل Spin-down
   (بعد 15 دقيقة سكون) أو إعادة نشر، وقاعدة SQLite ملف. لازم **Postgres**:
   - **New +** ← **Postgres** ← **Free** ← **Create Database**.
   - افتح قاعدة البيانات ← **Connect** ← انسخ **Internal Database URL**.
   - ارجع للـ Web Service ← **Environment** ← ضيف `DATABASE_URL` بالقيمة دي ← **Save**.
   - **Manual Deploy** ← **Deploy latest commit**.
   - ⚠️ قاعدة البيانات المجانية عند Render بتخلص بعد **30 يوم** — قبل ما تبيع بجد لازم ترقّيها لخطة مدفوعة.
2. **أول فتح بعد سكون بياخد حوالي دقيقة** (الصفحة بتقف على شاشة تحميل من Render). ده طبيعي في الخطة المجانية.
3. **كلمات المرور التجريبية مش هتتولد على الموقع** — أمر النشر بيشغّل `seed --content-only`
   اللي بيضيف دورتين للتجربة بدون أي حسابات تجريبية. حسابك انت هو `ADMIN_EMAIL`.
4. **متحطّش** `SECRET_KEY` القديم ولا `DEBUG=1` على الموقع العام.
5. لو حصل خطأ في النشر، من Render: **Logs** ← انسخ آخر 20 سطر وابعتهم.
