import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify


def arabic_slug(value, fallback):
    """slugify() removes Arabic letters, so fall back to a short random code."""
    slug = slugify(value, allow_unicode=True)
    if not slug:
        slug = f"{fallback}-{uuid.uuid4().hex[:6]}"
    return slug[:60]


class Course(models.Model):
    title = models.CharField("عنوان الدورة", max_length=160)
    slug = models.SlugField("الرابط", max_length=80, unique=True, blank=True)
    short_description = models.CharField("وصف قصير", max_length=220, blank=True)
    description = models.TextField("الوصف الكامل", blank=True)
    teacher_name = models.CharField("اسم المعلّم", max_length=120, blank=True)
    is_published = models.BooleanField("منشورة", default=True)
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)

    class Meta:
        verbose_name = "دورة"
        verbose_name_plural = "الدورات"
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            base = arabic_slug(self.title, "course")
            slug = base
            i = 2
            while Course.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{i}"
                i += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("core:course_detail", args=[self.slug])

    @property
    def lessons_count(self):
        return self.lessons.count()

    @property
    def quizzes_count(self):
        return self.quizzes.filter(is_published=True).count()

    @property
    def questions_count(self):
        return Question.objects.filter(quiz__course=self, quiz__is_published=True).count()


class Lesson(models.Model):
    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="lessons", verbose_name="الدورة"
    )
    title = models.CharField("عنوان الدرس", max_length=160)
    content = models.TextField("محتوى الدرس", blank=True)
    video_url = models.URLField("رابط فيديو (اختياري)", blank=True)
    order = models.PositiveIntegerField("الترتيب", default=1)

    class Meta:
        verbose_name = "درس"
        verbose_name_plural = "الدروس"
        ordering = ["order", "id"]

    def __str__(self):
        return self.title


class Quiz(models.Model):
    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="quizzes", verbose_name="الدورة"
    )
    title = models.CharField("عنوان الاختبار", max_length=160)
    description = models.TextField("تعليمات الاختبار", blank=True)
    pass_mark = models.PositiveIntegerField("درجة النجاح (%)", default=60)
    POLICY_LOCK_FIRST = "lock_first"
    POLICY_FIRST_WINS = "first_wins"
    POLICY_NEW_WINS = "new_wins"
    SESSION_POLICIES = [
        (POLICY_LOCK_FIRST, "تُقفل النافذة الأولى ويُنبَّه الجديدة (موصى به)"),
        (POLICY_FIRST_WINS, "تبقى النافذة الأولى وتُمنع الجديدة"),
        (POLICY_NEW_WINS, "النافذة الجديدة تستكمل تلقائيًا"),
    ]
    new_session_policy = models.CharField(
        "عند فتح المحاولة في نافذة أو جهاز آخر",
        max_length=16,
        choices=SESSION_POLICIES,
        default=POLICY_LOCK_FIRST,
        help_text="يُطبَّق أثناء الاختبار فقط: ماذا يحدث لو فُتحت نفس المحاولة في تبويب أو جهاز آخر.",
    )
    max_warnings = models.PositiveIntegerField(
        "عدد الإنذارات المسموحة قبل التسليم التلقائي",
        default=3,
        help_text="كل خروج من صفحة الاختبار يُحتسب إنذارًا. عند الوصول لهذا الرقم يُسلَّم الاختبار تلقائيًا وتُحتسب الدرجة.",
    )
    is_published = models.BooleanField("منشور", default=True)
    order = models.PositiveIntegerField("الترتيب", default=1)

    class Meta:
        verbose_name = "اختبار"
        verbose_name_plural = "الاختبارات"
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.title} — {self.course.title}"

    @property
    def max_score(self):
        return self.questions.count()

    @property
    def is_ready(self):
        return self.questions.exists()

    @property
    def counted_kinds(self):
        return (AttemptViolation.KIND_BLUR, AttemptViolation.KIND_HIDDEN, AttemptViolation.KIND_FULLSCREEN)

    def best_attempt(self, student):
        return (
            self.attempts.filter(student=student, finished_at__isnull=False)
            .order_by("-percent", "-finished_at")
            .first()
        )


class Question(models.Model):
    quiz = models.ForeignKey(
        Quiz, on_delete=models.CASCADE, related_name="questions", verbose_name="الاختبار"
    )
    text = models.CharField("نص السؤال", max_length=400)
    order = models.PositiveIntegerField("الترتيب", default=1)

    class Meta:
        verbose_name = "سؤال"
        verbose_name_plural = "الأسئلة"
        ordering = ["order", "id"]

    def __str__(self):
        return self.text[:80]


class Choice(models.Model):
    question = models.ForeignKey(
        Question, on_delete=models.CASCADE, related_name="choices", verbose_name="السؤال"
    )
    text = models.CharField("نص الاختيار", max_length=300)
    is_correct = models.BooleanField("الإجابة الصحيحة", default=False)
    order = models.PositiveIntegerField("الترتيب", default=1)

    class Meta:
        verbose_name = "اختيار"
        verbose_name_plural = "الاختيارات"
        ordering = ["order", "id"]

    def __str__(self):
        return self.text[:60]


class Enrollment(models.Model):
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="enrollments",
        verbose_name="الطالب",
    )
    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="enrollments", verbose_name="الدورة"
    )
    created_at = models.DateTimeField("تاريخ التسجيل", auto_now_add=True)

    class Meta:
        verbose_name = "تسجيل في دورة"
        verbose_name_plural = "التسجيلات"
        unique_together = ("student", "course")

    def __str__(self):
        return f"{self.student} — {self.course}"


class LessonProgress(models.Model):
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="lesson_progress"
    )
    lesson = models.ForeignKey(
        Lesson, on_delete=models.CASCADE, related_name="progress"
    )
    completed_at = models.DateTimeField("تاريخ الإكمال", auto_now_add=True)

    class Meta:
        verbose_name = "إكمال درس"
        verbose_name_plural = "إكمال الدروس"
        unique_together = ("student", "lesson")

    def __str__(self):
        return f"{self.student} — {self.lesson}"


class Attempt(models.Model):
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="attempts",
        verbose_name="الطالب",
    )
    quiz = models.ForeignKey(
        Quiz, on_delete=models.CASCADE, related_name="attempts", verbose_name="الاختبار"
    )
    score = models.PositiveIntegerField("الدرجة", default=0)
    max_score = models.PositiveIntegerField("الدرجة الكاملة", default=0)
    percent = models.PositiveIntegerField("النسبة %", default=0)
    passed = models.BooleanField("ناجح", default=False)
    started_at = models.DateTimeField("وقت البدء", auto_now_add=True)
    finished_at = models.DateTimeField("وقت الانتهاء", null=True, blank=True)
    warnings = models.PositiveIntegerField("الإنذارات المستخدمة", default=0)
    auto_submitted = models.BooleanField("سُلِّم تلقائيًا", default=False)
    client_token = models.CharField(max_length=64, blank=True, default="")
    opened_session = models.CharField(max_length=64, blank=True, default="")
    last_seen_at = models.DateTimeField("آخر نشاط", null=True, blank=True)
    locked_out = models.BooleanField("أُوقفت من جلسة أخرى", default=False)

    class Meta:
        verbose_name = "محاولة اختبار"
        verbose_name_plural = "محاولات الاختبارات"
        ordering = ["-finished_at", "-id"]

    def __str__(self):
        return f"{self.student} — {self.quiz} ({self.percent}%)"


class AttemptViolation(models.Model):
    """سجل مخالفات محاولة الاختبار (خروج من الصفحة، نسخ، لصق...)."""

    KIND_BLUR = "blur"
    KIND_HIDDEN = "hidden"
    KIND_FULLSCREEN = "fullscreen_exit"
    KIND_COPY = "copy"
    KIND_CUT = "cut"
    KIND_PASTE = "paste"
    KIND_CONTEXT = "contextmenu"
    KIND_SELECT = "select"
    KIND_MULTI = "multi_session"
    KIND_TAKEOVER = "takeover"
    KIND_AUTO = "auto_submit"

    KINDS = [
        (KIND_BLUR, "خروج من نافذة الاختبار"),
        (KIND_HIDDEN, "إخفاء التبويب أو تبديل التطبيق"),
        (KIND_FULLSCREEN, "خروج من وضع ملء الشاشة"),
        (KIND_COPY, "محاولة نسخ"),
        (KIND_CUT, "محاولة قص"),
        (KIND_PASTE, "محاولة لصق"),
        (KIND_CONTEXT, "محاولة فتح القائمة اليمنى"),
        (KIND_SELECT, "محاولة تحديد نص"),
        (KIND_MULTI, "فتح المحاولة في نافذة أو جهاز آخر"),
        (KIND_TAKEOVER, "استكمال المحاولة من نافذة أو جهاز آخر"),
        (KIND_AUTO, "تسليم تلقائي بعد استهلاك الإنذارات"),
    ]

    attempt = models.ForeignKey(
        Attempt, on_delete=models.CASCADE, related_name="violations", verbose_name="المحاولة"
    )
    kind = models.CharField("نوع المخالفة", max_length=32, choices=KINDS)
    counted = models.BooleanField("محسوبة كإنذار", default=False)
    detail = models.CharField("تفاصيل", max_length=200, blank=True)
    created_at = models.DateTimeField("التاريخ والوقت", auto_now_add=True)

    class Meta:
        verbose_name = "مخالفة في اختبار"
        verbose_name_plural = "مخالفات الاختبارات"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return self.get_kind_display()


class Answer(models.Model):
    attempt = models.ForeignKey(
        Attempt, on_delete=models.CASCADE, related_name="answers", verbose_name="المحاولة"
    )
    question = models.ForeignKey(
        Question, on_delete=models.CASCADE, verbose_name="السؤال"
    )
    choice = models.ForeignKey(
        Choice, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="الاختيار"
    )

    class Meta:
        verbose_name = "إجابة"
        verbose_name_plural = "الإجابات"

    def __str__(self):
        return f"{self.question}"


class Profile(models.Model):
    """بيانات إضافية لكل حساب: رقم الهاتف وتأكيد البريد."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile", verbose_name="المستخدم"
    )
    phone = models.CharField("رقم الهاتف", max_length=20, blank=True)
    email_verified = models.BooleanField("البريد مُؤكَّد", default=False)
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)

    class Meta:
        verbose_name = "ملف مستخدم"
        verbose_name_plural = "ملفات المستخدمين"

    def __str__(self):
        return f"{self.user} — {self.phone}"

    @classmethod
    def for_user(cls, user):
        profile, _ = cls.objects.get_or_create(user=user)
        return profile


class VerificationCode(models.Model):
    """كود تحقق يُرسل على البريد الإلكتروني (تأكيد الحساب أو استعادة كلمة المرور)."""

    TTL_MINUTES = 10
    MAX_ATTEMPTS = 5
    RESEND_COOLDOWN_SECONDS = 60
    MAX_PER_HOUR = 5

    PURPOSE_VERIFY = "verify"
    PURPOSE_RESET = "reset"
    PURPOSES = [
        (PURPOSE_VERIFY, "تأكيد البريد الإلكتروني"),
        (PURPOSE_RESET, "استعادة كلمة المرور"),
    ]
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="verification_codes", verbose_name="المستخدم"
    )
    code_hash = models.CharField("بصمة الكود", max_length=128)
    purpose = models.CharField("الغرض", max_length=10, choices=PURPOSES, default=PURPOSE_VERIFY)
    created_at = models.DateTimeField("تاريخ الإرسال", auto_now_add=True)
    expires_at = models.DateTimeField("ينتهي في")
    attempts = models.PositiveSmallIntegerField("عدد المحاولات", default=0)
    consumed_at = models.DateTimeField("استُخدم في", null=True, blank=True)

    class Meta:
        verbose_name = "كود تحقق"
        verbose_name_plural = "أكواد التحقق"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"كود {self.get_purpose_display()} — {self.user}"

    @property
    def expired(self):
        return timezone.now() >= self.expires_at

    @property
    def usable(self):
        return self.consumed_at is None and not self.expired and self.attempts < self.MAX_ATTEMPTS

    @classmethod
    def latest_for(cls, user, purpose=PURPOSE_VERIFY):
        return (
            cls.objects.filter(user=user, purpose=purpose, consumed_at__isnull=True)
            .order_by("-id")
            .first()
        )

    @classmethod
    def can_resend(cls, user, purpose=PURPOSE_VERIFY):
        """(مسموح؟, الثواني المتبقية, عدد الأكواد في آخر ساعة)."""
        last = cls.objects.filter(user=user, purpose=purpose).order_by("-id").first()
        now = timezone.now()
        if last:
            delta = (now - last.created_at).total_seconds()
            if delta < cls.RESEND_COOLDOWN_SECONDS:
                return False, int(cls.RESEND_COOLDOWN_SECONDS - delta), None
        per_hour = cls.objects.filter(
            user=user, purpose=purpose, created_at__gte=now - timedelta(hours=1)
        ).count()
        if per_hour >= cls.MAX_PER_HOUR:
            return False, 0, per_hour
        return True, 0, per_hour
