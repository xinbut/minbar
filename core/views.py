from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth import views as auth_views
from django.urls import reverse_lazy
from django.http import Http404, HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta
from django.views.decorators.http import require_POST

from .emails import check_code, issue_code
from .forms import PasswordResetRequestForm, SetPasswordForm, SignUpForm, VerifyCodeForm
from .models import (
    Answer,
    Attempt,
    AttemptViolation,
    Choice,
    Course,
    Enrollment,
    Lesson,
    VerificationCode,
    LessonProgress,
    Profile,
    Quiz,
)


def home(request):
    courses = Course.objects.filter(is_published=True)
    return render(request, "home.html", {"courses": courses})


def signup(request):
    if request.user.is_authenticated:
        return redirect("core:dashboard")
    form = SignUpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        sent = _send_code(user, request)
        if sent:
            messages.success(request, "أنشأنا حسابك، وبعتنا كود تأكيد على بريدك. اكتبه تحت لتكمّل الدخول.")
        return redirect("core:verify_email")
    return render(request, "signup.html", {"form": form})


def _send_code(user, request=None, purpose=VerificationCode.PURPOSE_VERIFY):
    """يبعت كود تحقق ويرجع True/False بدل ما الصفحة تقع لو إعدادات البريد غلط."""
    try:
        issue_code(user, purpose)
        return True
    except Exception as error:  # SMTP غير مضبوط أو الشبكة مقطوعة
        print(f"[minbar] تعذّر إرسال كود التحقق: {error}")
        if request is not None:
            messages.error(
                request, "تعذّر إرسال كود التأكيد. تأكد من إعدادات البريد (SMTP) في المنصة."
            )
        return False


@login_required
def verify_email(request):
    """صفحة إدخال كود تأكيد البريد — إجباري قبل استخدام المنصة."""
    profile = Profile.for_user(request.user)
    if profile.email_verified or request.user.is_staff:
        return redirect("core:dashboard")

    form = VerifyCodeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        ok, error = check_code(
            request.user, form.cleaned_data["code"], VerificationCode.PURPOSE_VERIFY
        )
        if ok:
            profile.email_verified = True
            profile.save(update_fields=["email_verified"])
            messages.success(request, "تم تأكيد بريدك الإلكتروني. أهلاً بك في منبر!")
            next_url = request.GET.get("next") or request.POST.get("next")
            if next_url and next_url.startswith("/"):
                return redirect(next_url)
            return redirect("core:dashboard")
        form.add_error("code", error)

    allowed, wait_seconds, per_hour = VerificationCode.can_resend(
        request.user, VerificationCode.PURPOSE_VERIFY
    )
    return render(
        request,
        "verify.html",
        {
            "form": form,
            "email": request.user.email,
            "wait_seconds": wait_seconds,
            "per_hour": per_hour,
            "can_resend": allowed,
            "next": request.GET.get("next", ""),
            "ttl": VerificationCode.TTL_MINUTES,
            "max_per_hour": VerificationCode.MAX_PER_HOUR,
        },
    )


@login_required
@require_POST
def resend_code(request):
    profile = Profile.for_user(request.user)
    if profile.email_verified:
        return redirect("core:dashboard")
    allowed, wait_seconds, per_hour = VerificationCode.can_resend(
        request.user, VerificationCode.PURPOSE_VERIFY
    )
    if not allowed:
        if wait_seconds:
            messages.warning(request, f"استنى {wait_seconds} ثانية قبل ما تطلب كود جديد.")
        else:
            messages.warning(
                request, f"وصلت للحد الأقصى ({EmailCode.MAX_PER_HOUR} أكواد في الساعة). جرّب بعد شوية."
            )
        return redirect("core:verify_email")
    if _send_code(request.user, request):
        messages.success(request, "بعتنا كودًا جديدًا على بريدك.")
    else:
        messages.error(request, "تعذّر إرسال الكود. تأكد من إعدادات البريد في المنصة.")
    return redirect("core:verify_email")


# ---------- استعادة كلمة المرور (بالبريد الإلكتروني) ----------

RESET_UID = "pwd_reset_uid"
RESET_OK = "pwd_reset_ok"


def password_reset_request(request):
    if request.user.is_authenticated:
        messages.info(request, "أنت داخل بحساب بالفعل. غيّر كلمة المرور من صفحة حسابك.")
        return redirect("core:dashboard")
    form = PasswordResetRequestForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = User.objects.filter(email__iexact=form.cleaned_data["email"]).first()
        if user is None:
            form.add_error("email", "مفيش حساب مسجّل بالبريد ده.")
        else:
            allowed, wait_seconds, per_hour = VerificationCode.can_resend(
                user, VerificationCode.PURPOSE_RESET
            )
            if not allowed:
                if wait_seconds:
                    form.add_error(None, f"استنى {wait_seconds} ثانية قبل ما تطلب كود جديد.")
                else:
                    form.add_error(None, "طلبت أكوادًا كثيرة في آخر ساعة. جرّب بعد شوية.")
            else:
                request.session[RESET_UID] = user.id
                request.session[RESET_OK] = False
                if _send_code(user, request, VerificationCode.PURPOSE_RESET):
                    messages.success(request, "بعتنا كود استعادة على بريدك الإلكتروني.")
                return redirect("core:password_reset_verify")
    return render(request, "password_reset_request.html", {"form": form})


def password_reset_verify(request):
    user = User.objects.filter(pk=request.session.get(RESET_UID)).first()
    if user is None:
        messages.info(request, "ابدأ باستعادة كلمة المرور من جديد.")
        return redirect("core:password_reset_request")

    form = VerifyCodeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        ok, error = check_code(user, form.cleaned_data["code"], VerificationCode.PURPOSE_RESET)
        if ok:
            request.session[RESET_OK] = True
            return redirect("core:password_reset_set")
        form.add_error("code", error)

    allowed, wait_seconds, per_hour = VerificationCode.can_resend(
        user, VerificationCode.PURPOSE_RESET
    )
    return render(
        request,
        "password_reset_verify.html",
        {
            "form": form,
            "email": user.email,
            "wait_seconds": wait_seconds,
            "can_resend": allowed,
            "ttl": VerificationCode.TTL_MINUTES,
            "max_per_hour": VerificationCode.MAX_PER_HOUR,
        },
    )


@require_POST
def password_reset_resend(request):
    user = User.objects.filter(pk=request.session.get(RESET_UID)).first()
    if user is None:
        return redirect("core:password_reset_request")
    allowed, wait_seconds, per_hour = VerificationCode.can_resend(
        user, VerificationCode.PURPOSE_RESET
    )
    if not allowed:
        if wait_seconds:
            messages.warning(request, f"استنى {wait_seconds} ثانية قبل ما تطلب كود جديد.")
        else:
            messages.warning(request, "وصلت للحد الأقصى من الأكواد. جرّب بعد شوية.")
        return redirect("core:password_reset_verify")
    if _send_code(user, request, VerificationCode.PURPOSE_RESET):
        messages.success(request, "بعتنا كودًا جديدًا على بريدك.")
    return redirect("core:password_reset_verify")


def password_reset_set(request):
    user = User.objects.filter(pk=request.session.get(RESET_UID)).first()
    if user is None or not request.session.get(RESET_OK):
        messages.info(request, "لازم تأكيد الكود الأول قبل تغيير كلمة المرور.")
        return redirect("core:password_reset_request")

    form = SetPasswordForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user.set_password(form.cleaned_data["password1"])
        user.save(update_fields=["password"])
        # إثبات الوصول للبريد يُعتبر تأكيدًا له
        profile = Profile.for_user(user)
        if not profile.email_verified:
            profile.email_verified = True
            profile.save(update_fields=["email_verified"])
        request.session.pop(RESET_UID, None)
        request.session.pop(RESET_OK, None)
        messages.success(request, "تم تغيير كلمة المرور. سجّل دخولك بكلمة المرور الجديدة.")
        return redirect("core:login")
    return render(request, "password_reset_set.html", {"form": form, "email": user.email})


class MinbarLogoutView(auth_views.LogoutView):
    next_page = "/"


class MinbarLoginView(auth_views.LoginView):
    """دخول بالبريد، ولو الحساب لسه مش مؤكد نوديه لصفحة الكود."""

    template_name = "registration/login.html"

    def get_form_class(self):
        from .forms import LoginForm

        return LoginForm

    def get_success_url(self):
        user = self.request.user
        if user.is_authenticated and not user.is_staff:
            profile = Profile.objects.filter(user=user).first()
            if profile is None or not profile.email_verified:
                return reverse_lazy("core:verify_email")
        return super().get_success_url()


def _student_enrolled(user, course):
    return Enrollment.objects.filter(student=user, course=course).exists()


def _course_progress(user, course):
    total = course.lessons.count()
    done = LessonProgress.objects.filter(student=user, lesson__course=course).count()
    percent = round(done * 100 / total) if total else 0
    return done, total, percent


@login_required
def dashboard(request):
    enrollments = (
        Enrollment.objects.filter(student=request.user)
        .select_related("course")
        .order_by("-created_at")
    )
    cards = []
    for enrollment in enrollments:
        course = enrollment.course
        done, total, percent = _course_progress(request.user, course)
        attempts = Attempt.objects.filter(
            student=request.user, quiz__course=course, finished_at__isnull=False
        ).select_related("quiz")
        best = max((a.percent for a in attempts), default=None)
        cards.append(
            {
                "course": course,
                "done": done,
                "total": total,
                "percent": percent,
                "attempts": attempts.count(),
                "best": best,
            }
        )

    all_attempts = Attempt.objects.filter(student=request.user, finished_at__isnull=False)
    avg = round(sum(a.percent for a in all_attempts) / all_attempts.count()) if all_attempts.exists() else None
    stats = {
        "courses": len(cards),
        "attempts": all_attempts.count(),
        "avg": avg,
        "best": max((a.percent for a in all_attempts), default=None),
    }
    recent = all_attempts.select_related("quiz", "quiz__course").order_by("-finished_at")[:6]
    available = Course.objects.filter(is_published=True).exclude(
        id__in=[e.course_id for e in enrollments]
    )
    return render(
        request,
        "dashboard.html",
        {"cards": cards, "stats": stats, "recent": recent, "available": available},
    )


def course_detail(request, slug):
    course = get_object_or_404(Course, slug=slug, is_published=True)
    enrolled = request.user.is_authenticated and _student_enrolled(request.user, course)
    progress = None
    if enrolled:
        done, total, percent = _course_progress(request.user, course)
        progress = {"done": done, "total": total, "percent": percent}
    quizzes = []
    for quiz in course.quizzes.filter(is_published=True):
        best = quiz.best_attempt(request.user) if request.user.is_authenticated else None
        quizzes.append({"quiz": quiz, "best": best})
    completed_lessons = set()
    if request.user.is_authenticated:
        completed_lessons = set(
            LessonProgress.objects.filter(
                student=request.user, lesson__course=course
            ).values_list("lesson_id", flat=True)
        )
    return render(
        request,
        "course_detail.html",
        {
            "course": course,
            "enrolled": enrolled,
            "progress": progress,
            "quizzes": quizzes,
            "completed_lessons": completed_lessons,
        },
    )


@login_required
def enroll(request, slug):
    course = get_object_or_404(Course, slug=slug, is_published=True)
    if request.method == "POST":
        Enrollment.objects.get_or_create(student=request.user, course=course)
        messages.success(request, f"تم تسجيلك في دورة «{course.title}».")
    return redirect("core:course_detail", slug=course.slug)


@login_required
def lesson_view(request, lesson_id):
    lesson = get_object_or_404(Lesson.objects.select_related("course"), pk=lesson_id)
    if not _student_enrolled(request.user, lesson.course):
        messages.info(request, "سجّل في الدورة أولاً لعرض الدروس.")
        return redirect("core:course_detail", slug=lesson.course.slug)
    if request.method == "POST":
        LessonProgress.objects.get_or_create(student=request.user, lesson=lesson)
        messages.success(request, "تم تسجيل إكمال الدرس.")
        return redirect("core:lesson", lesson_id=lesson.id)
    done = LessonProgress.objects.filter(student=request.user, lesson=lesson).exists()
    siblings = list(lesson.course.lessons.all())
    index = siblings.index(lesson)
    next_lesson = siblings[index + 1] if index + 1 < len(siblings) else None
    return render(
        request,
        "lesson.html",
        {"lesson": lesson, "done": done, "next_lesson": next_lesson},
    )


# ---------- أدوات المحاولة ومكافحة الغش ----------

COUNTED_KINDS = (AttemptViolation.KIND_BLUR, AttemptViolation.KIND_HIDDEN, AttemptViolation.KIND_FULLSCREEN)


def _attempt_session_key(quiz):
    return f"quiz_attempt_{quiz.id}"


def _resume_attempt(request, quiz):
    """المحاولة الجارية لهذا الطالب في هذا الاختبار (إن وُجدت)."""
    attempt_id = request.session.get(_attempt_session_key(quiz))
    if not attempt_id:
        return None
    attempt = Attempt.objects.filter(pk=attempt_id, student=request.user, quiz=quiz).first()
    if attempt and attempt.finished_at:
        return None
    return attempt


def _grade(attempt, data, auto=False):
    """تصحيح المحاولة من بيانات النموذج وتثبيت النتيجة."""
    questions = list(attempt.quiz.questions.prefetch_related("choices"))
    attempt.answers.all().delete()
    score = 0
    for question in questions:
        raw = data.get(f"q_{question.id}")
        choice = question.choices.filter(pk=raw).first() if raw else None
        Answer.objects.create(attempt=attempt, question=question, choice=choice)
        if choice and choice.is_correct:
            score += 1
    total = len(questions)
    attempt.score = score
    attempt.max_score = total
    attempt.percent = round(score * 100 / total) if total else 0
    attempt.passed = attempt.percent >= attempt.quiz.pass_mark
    attempt.auto_submitted = auto
    attempt.finished_at = timezone.now()
    attempt.save()
    return attempt


def _active_recently(attempt, seconds=150):
    return bool(
        attempt.last_seen_at
        and (timezone.now() - attempt.last_seen_at).total_seconds() < seconds
    )


def _log_once(attempt, kind, detail="", within=60):
    """لا نكرّر نفس المخالفة في السجل كل ثانية."""
    if attempt.violations.filter(
        kind=kind, created_at__gte=timezone.now() - timedelta(seconds=within)
    ).exists():
        return
    AttemptViolation.objects.create(attempt=attempt, kind=kind, detail=detail[:200])


def _attempt_state(attempt):
    state = {
        "warnings": attempt.warnings,
        "max": attempt.quiz.max_warnings,
        "finished": bool(attempt.finished_at),
        "redirect": reverse("core:quiz_result", args=[attempt.id]) if attempt.finished_at else "",
        "auto_submitted": attempt.auto_submitted,
        "policy": attempt.quiz.new_session_policy,
    }
    return state


def _own_attempt(request, attempt_id):
    attempt = get_object_or_404(Attempt.objects.select_related("quiz"), pk=attempt_id)
    if attempt.student != request.user:
        raise Http404
    return attempt


@login_required
def quiz_take(request, quiz_id):
    quiz = get_object_or_404(Quiz.objects.select_related("course"), pk=quiz_id, is_published=True)
    if not _student_enrolled(request.user, quiz.course):
        messages.info(request, "سجّل في الدورة أولاً لأداء الاختبار.")
        return redirect("core:course_detail", slug=quiz.course.slug)
    questions = list(quiz.questions.prefetch_related("choices"))
    if not questions:
        messages.warning(request, "هذا الاختبار لا يحتوي على أسئلة بعد.")
        return redirect("core:course_detail", slug=quiz.course.slug)

    if request.method == "POST":
        attempt = _resume_attempt(request, quiz)
        if attempt is None:
            attempt = Attempt.objects.create(
                student=request.user, quiz=quiz, max_score=len(questions)
            )
        _grade(attempt, request.POST)
        request.session.pop(_attempt_session_key(quiz), None)
        return redirect("core:quiz_result", attempt_id=attempt.id)

    attempt = _resume_attempt(request, quiz)
    if attempt is None:
        attempt = Attempt.objects.create(
            student=request.user, quiz=quiz, max_score=len(questions)
        )
    request.session[_attempt_session_key(quiz)] = attempt.id

    # منع فتح نفس المحاولة في أكثر من جهاز/جلسة في نفس الوقت
    session_key = request.session.session_key or ""
    conflict = (
        attempt.opened_session
        and session_key
        and attempt.opened_session != session_key
        and _active_recently(attempt)
    )
    if conflict:
        _log_once(attempt, AttemptViolation.KIND_MULTI, "جلسة أو جهاز آخر")
        policy = quiz.new_session_policy
        if policy == Quiz.POLICY_NEW_WINS:
            attempt.opened_session = session_key
            attempt.client_token = ""
            attempt.locked_out = False
            attempt.save(update_fields=["opened_session", "client_token", "locked_out"])
        else:
            if policy == Quiz.POLICY_LOCK_FIRST:
                attempt.locked_out = True
                attempt.save(update_fields=["locked_out"])
            return render(
                request,
                "attempt_locked.html",
                {
                    "quiz": quiz,
                    "attempt": attempt,
                    "allow_takeover": policy == Quiz.POLICY_LOCK_FIRST,
                    "first_wins": policy == Quiz.POLICY_FIRST_WINS,
                },
            )

    attempt.locked_out = False
    attempt.opened_session = session_key
    attempt.last_seen_at = timezone.now()
    attempt.save(update_fields=["opened_session", "last_seen_at", "locked_out"])
    return render(
        request,
        "quiz_take.html",
        {
            "quiz": quiz,
            "questions": questions,
            "attempt": attempt,
            "max_warnings": quiz.max_warnings,
        },
    )


@login_required
@require_POST
def attempt_takeover(request, attempt_id):
    """استكمال المحاولة من الجهاز/النافذة الحالية (تُقفل الأخرى)."""
    attempt = _own_attempt(request, attempt_id)
    if attempt.finished_at:
        return redirect("core:quiz_result", attempt_id=attempt.id)
    if attempt.quiz.new_session_policy == Quiz.POLICY_FIRST_WINS and _active_recently(attempt):
        messages.info(request, "المحاولة مفتوحة الآن في نافذة أو جهاز آخر. أكملها من هناك.")
        return redirect("core:quiz_take", quiz_id=attempt.quiz_id)
    AttemptViolation.objects.create(
        attempt=attempt, kind=AttemptViolation.KIND_TAKEOVER, detail="طلب استكمال من جلسة أو جهاز آخر"
    )
    attempt.locked_out = False
    attempt.opened_session = request.session.session_key or ""
    attempt.client_token = ""
    attempt.last_seen_at = timezone.now()
    attempt.last_seen_at = timezone.now()
    attempt.save(update_fields=["opened_session", "client_token", "last_seen_at", "locked_out"])
    request.session[_attempt_session_key(attempt.quiz)] = attempt.id
    return redirect("core:quiz_take", quiz_id=attempt.quiz_id)


@login_required
@require_POST
def attempt_hello(request, attempt_id):
    """تسجيل فتح صفحة الاختبار في نافذة/تبويب محدد."""
    attempt = _own_attempt(request, attempt_id)
    if attempt.finished_at:
        return JsonResponse(_attempt_state(attempt))
    client = (request.POST.get("client") or "")[:64]
    if not client:
        return JsonResponse({"error": "missing client"}, status=400)
    if attempt.client_token and attempt.client_token != client:
        _log_once(attempt, AttemptViolation.KIND_MULTI, "نافذة أو تبويب آخر")
        policy = attempt.quiz.new_session_policy
        if policy == Quiz.POLICY_FIRST_WINS:
            state = _attempt_state(attempt)
            state.update({"locked": True, "blocked": True})
            return JsonResponse(state)
        if policy == Quiz.POLICY_LOCK_FIRST:
            # الجلسة الأولى تُوقف، والجديدة تُنبَّه قبل أن تستكمل
            attempt.locked_out = True
            attempt.save(update_fields=["locked_out"])
            state = _attempt_state(attempt)
            state["locked"] = True
            return JsonResponse(state)
    attempt.client_token = client
    attempt.locked_out = False
    attempt.opened_session = request.session.session_key or ""
    attempt.last_seen_at = timezone.now()
    attempt.save(update_fields=["client_token", "opened_session", "last_seen_at", "locked_out"])
    return JsonResponse(_attempt_state(attempt))


@login_required
@require_POST
def attempt_ping(request, attempt_id):
    """نبضة دورية: هل ما زالت هذه النافذة هي المتحكمة في المحاولة؟"""
    attempt = _own_attempt(request, attempt_id)
    client = (request.POST.get("client") or "")[:64]
    state = _attempt_state(attempt)
    if not attempt.finished_at:
        if attempt.locked_out or (attempt.client_token and client and attempt.client_token != client):
            state["locked"] = True
        else:
            attempt.last_seen_at = timezone.now()
            attempt.save(update_fields=["last_seen_at"])
    return JsonResponse(state)


@login_required
@require_POST
def attempt_violation(request, attempt_id):
    """تسجيل مخالفة، واحتسابها كإنذار إن كانت من نوع الخروج، والتسليم التلقائي عند الحد."""
    attempt = _own_attempt(request, attempt_id)
    if attempt.finished_at:
        return JsonResponse(_attempt_state(attempt))

    client = (request.POST.get("client") or "")[:64]
    if attempt.client_token and client and attempt.client_token != client:
        return JsonResponse({"locked": True})

    kind = request.POST.get("kind") or ""
    if kind not in dict(AttemptViolation.KINDS):
        return JsonResponse({"error": "bad kind"}, status=400)

    counted = kind in COUNTED_KINDS
    AttemptViolation.objects.create(
        attempt=attempt,
        kind=kind,
        counted=counted,
        detail=(request.POST.get("detail") or "")[:200],
    )
    if counted:
        attempt.warnings += 1
    attempt.last_seen_at = timezone.now()
    attempt.save(update_fields=["warnings", "last_seen_at"])

    state = _attempt_state(attempt)
    if counted and attempt.warnings >= attempt.quiz.max_warnings:
        AttemptViolation.objects.create(
            attempt=attempt, kind=AttemptViolation.KIND_AUTO, detail="تسليم تلقائي"
        )
        _grade(attempt, request.POST, auto=True)
        state = _attempt_state(attempt)
        state["auto_submit"] = True
    return JsonResponse(state)


@login_required
def quiz_result(request, attempt_id):
    attempt = get_object_or_404(
        Attempt.objects.select_related("quiz", "quiz__course"), pk=attempt_id
    )
    if attempt.student != request.user and not request.user.is_staff:
        raise Http404
    answers = attempt.answers.select_related("question", "choice").prefetch_related(
        "question__choices"
    )
    rows = []
    for answer in answers:
        correct = answer.question.choices.filter(is_correct=True).first()
        rows.append({"answer": answer, "correct": correct})
    return render(
        request,
        "quiz_result.html",
        {"attempt": attempt, "rows": rows},
    )


@login_required
def teacher_panel(request):
    if not request.user.is_staff:
        messages.info(request, "هذه الصفحة للمعلّمين فقط.")
        return redirect("core:dashboard")
    courses = Course.objects.all()
    return render(
        request,
        "teacher.html",
        {
            "courses": courses,
            "students": User.objects.filter(is_staff=False).count(),
            "attempts": Attempt.objects.count(),
        },
    )


def demo_login(request):
    """Development helper: sign in as the seeded demo student."""
    username = request.GET.get("user", "student")
    user = User.objects.filter(username=username).first()
    if not user:
        raise Http404
    user.backend = "django.contrib.auth.backends.ModelBackend"
    login(request, user)
    return HttpResponseRedirect(request.GET.get("next", "/dashboard/"))
