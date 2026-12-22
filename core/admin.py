from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User

from .models import (
    Answer,
    Attempt,
    AttemptViolation,
    Choice,
    Course,
    VerificationCode,
    Enrollment,
    Lesson,
    LessonProgress,
    Profile,
    Question,
    Quiz,
)

admin.site.site_header = "منبر — لوحة التحكم"


class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False
    verbose_name_plural = "بيانات الطالب (الهاتف وتأكيد البريد)"
    fields = ("phone", "email_verified")


admin.site.unregister(User)


@admin.register(User)
class MinbarUserAdmin(UserAdmin):
    inlines = [ProfileInline]
    list_display = ("username", "first_name", "email", "phone_of", "verified_of", "is_staff", "is_active")
    search_fields = ("username", "first_name", "email", "profile__phone")

    @admin.display(description="الهاتف")
    def phone_of(self, obj):
        profile = getattr(obj, "profile", None)
        return profile.phone if profile else "—"

    @admin.display(description="البريد مُؤكَّد", boolean=True)
    def verified_of(self, obj):
        profile = getattr(obj, "profile", None)
        return bool(profile and profile.email_verified)


@admin.register(VerificationCode)
class VerificationCodeAdmin(admin.ModelAdmin):
    list_display = ("user", "purpose", "created_at", "expires_at", "attempts", "consumed_at")
    list_filter = ("purpose",)
    search_fields = ("user__email", "user__username")
    readonly_fields = ("user", "code_hash", "created_at", "expires_at", "attempts", "consumed_at")

    def has_add_permission(self, request):
        return False
admin.site.site_title = "منبر"
admin.site.index_title = "إدارة المحتوى والطلاب"


class LessonInline(admin.StackedInline):
    model = Lesson
    extra = 1
    fields = (("order", "title"), "video_url", "content")
    verbose_name_plural = "الدروس"


class QuizInline(admin.StackedInline):
    model = Quiz
    extra = 1
    fields = (("order", "title"), ("pass_mark", "max_warnings"), "new_session_policy", "is_published")


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("title", "teacher_name", "is_published", "lessons_count", "quizzes_count")
    list_editable = ("is_published",)
    search_fields = ("title", "description")
    prepopulated_fields = {}
    inlines = [LessonInline, QuizInline]
    fieldsets = (
        ("بيانات الدورة", {"fields": ("title", "short_description", "description", "teacher_name")}),
        ("النشر", {"fields": ("is_published",)}),
    )


class ChoiceInline(admin.TabularInline):
    model = Choice
    extra = 4
    fields = ("order", "text", "is_correct")


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ("title", "course", "pass_mark", "max_warnings", "is_published", "questions_count")
    list_filter = ("course", "is_published")
    list_editable = ("is_published", "pass_mark", "max_warnings")
    fieldsets = (
        ("بيانات الاختبار", {"fields": ("course", "title", "description", "order")}),
        (
            "الدرجات ومكافحة الغش",
            {
                "fields": ("pass_mark", "max_warnings", "new_session_policy", "is_published"),
                "description": "«عدد الإنذارات المسموحة»: كل خروج من صفحة الاختبار يُحتسب إنذارًا، وعند بلوغ هذا الرقم يُسلَّم الاختبار تلقائيًا وتُحتسب درجة الطالب كما هي. «عند فتح المحاولة في نافذة أو جهاز آخر»: تحكّم فيمن يكمل الاختبار.",
            },
        ),
    )
    inlines = []

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("course")

    @admin.display(description="عدد الأسئلة")
    def questions_count(self, obj):
        return obj.questions.count()


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("text", "quiz", "order", "choices_count")
    list_filter = ("quiz__course", "quiz")
    search_fields = ("text",)
    inlines = [ChoiceInline]

    @admin.display(description="عدد الاختيارات")
    def choices_count(self, obj):
        return obj.choices.count()


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("student", "course", "created_at")
    list_filter = ("course",)
    search_fields = ("student__username", "student__first_name")


class ViolationInline(admin.TabularInline):
    model = AttemptViolation
    extra = 0
    can_delete = False
    fields = ("created_at", "kind", "counted", "detail")
    readonly_fields = ("created_at", "kind", "counted", "detail")
    verbose_name_plural = "سجل المخالفات (خروج من الصفحة، نسخ، لصق...)"

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Attempt)
class AttemptAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "quiz",
        "percent",
        "passed",
        "warnings",
        "auto_submitted",
        "violations_count",
        "finished_at",
    )
    list_filter = ("passed", "auto_submitted", "quiz__course", "quiz")
    search_fields = ("student__username", "quiz__title")
    readonly_fields = (
        "student",
        "quiz",
        "score",
        "max_score",
        "percent",
        "passed",
        "started_at",
        "finished_at",
        "warnings",
        "auto_submitted",
    )
    inlines = [ViolationInline]
    exclude = ("client_token", "opened_session", "last_seen_at")
    fieldsets = (
        ("المحاولة", {"fields": ("student", "quiz", "started_at", "finished_at")}),
        ("النتيجة", {"fields": ("score", "max_score", "percent", "passed")}),
        (
            "مكافحة الغش",
            {
                "fields": ("warnings", "auto_submitted"),
                "description": "سجل المخالفات بالأسفل يعرض كل خروج من صفحة الاختبار وكل محاولة نسخ أو لصق، بوقتها ونوعها.",
            },
        ),
    )

    @admin.display(description="عدد المخالفات")
    def violations_count(self, obj):
        return obj.violations.count()


@admin.register(AttemptViolation)
class AttemptViolationAdmin(admin.ModelAdmin):
    list_display = ("created_at", "attempt", "kind", "counted", "detail")
    list_filter = ("kind", "counted")
    search_fields = ("attempt__student__username", "attempt__quiz__title", "detail")
    date_hierarchy = "created_at"
    readonly_fields = ("attempt", "kind", "counted", "detail", "created_at")

    def has_add_permission(self, request):
        return False


admin.site.register(Lesson)
admin.site.register(LessonProgress)
admin.site.register(Answer)
