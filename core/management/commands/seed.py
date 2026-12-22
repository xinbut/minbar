from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import (
    Answer,
    Profile,
    Attempt,
    Choice,
    Course,
    Enrollment,
    Lesson,
    LessonProgress,
    Question,
    Quiz,
)


COURSES = [
    {
        "title": "أساسيات البرمجة بلغة بايثون",
        "short_description": "من الصفر إلى كتابة أول برنامج: المتغيّرات، الشروط، الحلقات والدوال.",
        "description": "دورة تمهيدية لتعلم بايثون خطوة بخطوة، مناسبة لمن لم يكتب كودًا من قبل. كل درس قصير ومعه أمثلة عملية.",
        "teacher_name": "م. سارة عبد الرحمن",
        "lessons": [
            (
                "المتغيّرات وأنواع البيانات",
                "المتغيّر هو اسم نحفظ به قيمة في الذاكرة.\n\nفي بايثون لا نحتاج لكتابة نوع المتغيّر، البرنامج يفهمه من القيمة:\n\nname = \"عبدالله\"\nage = 20\nheight = 1.75\nis_student = True\n\nأهم الأنواع:\n- نص (str) بين علامات تنصيص\n- عدد صحيح (int)\n- عدد عشري (float)\n- قيمة منطقية (bool): True أو False\n\nيمكنك معرفة النوع بـ type(age).",
            ),
            (
                "الشروط والحلقات",
                "الشروط تسمح للبرنامج باتخاذ قرار:\n\nif age >= 18:\n    print(\"بالغ\")\nelse:\n    print(\"قاصر\")\n\nالحلقات تكرّر العمل:\n\nfor i in range(5):\n    print(i)\n\nwhile يكرّر طالما الشرط صحيح. احترس من الحلقة اللانهائية.",
            ),
            (
                "الدوال (Functions)",
                "الدالة كتلة كود لها اسم، نستخدمها عند الحاجة:\n\ndef greet(name):\n    return \"أهلاً \" + name\n\nprint(greet(\"سارة\"))\n\nالفائدة: لا تكرّر نفس الكود، وتقسّم البرنامج إلى أجزاء صغيرة مفهومة.",
            ),
            (
                "القوائم والقواميس",
                "القائمة تحفظ عدة قيم بالترتيب:\n\nmarks = [10, 8, 9]\nmarks.append(7)\n\nالقاموس يحفظ قيمة لكل مفتاح:\n\nstudent = {\"name\": \"عبدالله\", \"grade\": 90}\nprint(student[\"grade\"])\n\nالقواميس مفيدة لتمثيل سجل بيانات كامل.",
            ),
        ],
        "quiz": {
            "title": "اختبار الوحدة الأولى",
            "description": "خمسة أسئلة اختيار من متعدد على أساسيات بايثون. درجة النجاح 60%.",
            "pass_mark": 60,
            "questions": [
                (
                    "ما ناتج الطباعة print(type(5))؟",
                    ["<class 'int'>", "<class 'str'>", "<class 'float'>", "<class 'bool'>"],
                    0,
                ),
                (
                    "أي جملة تحفظ النص «أحمد» في متغيّر اسمه name؟",
                    ['name = "أحمد"', 'name == "أحمد"', 'print("أحمد")', 'str name = "أحمد"'],
                    0,
                ),
                (
                    "ما ناتج 3 + 4 * 2 في بايثون؟",
                    ["14", "11", "24", "9"],
                    1,
                ),
                (
                    "ما الذي يعيده المدى range(3)؟",
                    ["الأرقام 0 و1 و2", "الأرقام 1 و2 و3", "الأرقام 0 و1 و2 و3", "الرقم 3 فقط"],
                    0,
                ),
                (
                    "كيف نضيف عنصرًا لنهاية قائمة اسمها marks؟",
                    ["marks.append(5)", "marks.add(5)", "marks.push(5)", "marks += 5"],
                    0,
                ),
            ],
        },
    },
    {
        "title": "مقدمة في قواعد البيانات",
        "short_description": "الجداول والمفاتيح ولغة SQL، بأمثلة على قاعدة بيانات طلاب.",
        "description": "دورة قصيرة تشرح فكرة قاعدة البيانات العلائقية وكيف نصمّم جدولًا ونستخرج منه البيانات باستخدام SQL.",
        "teacher_name": "د. خالد مصطفى",
        "lessons": [
            (
                "ما هي قاعدة البيانات؟",
                "قاعدة البيانات مكان منظم لحفظ البيانات بحيث يمكن البحث فيها وتعديلها بسرعة.\n\nنظام إدارة قواعد البيانات (DBMS) هو البرنامج الذي يديرها، مثل MySQL وPostgreSQL وSQLite.",
            ),
            (
                "الجداول والمفاتيح",
                "الجدول يشبه ورقة إكسل: أعمدة (حقول) وصفوف (سجلات).\n\nالمفتاح الأساسي (Primary Key) عمود يميّز كل صف، مثل رقم الطالب.\n\nالمفتاح الأجنبي (Foreign Key) يربط صفًا في جدول بصف في جدول آخر.",
            ),
            (
                "لغة SQL الأساسية",
                "استخراج البيانات:\n\nSELECT name, grade FROM students WHERE grade >= 60;\n\nإضافة سجل:\n\nINSERT INTO students (name, grade) VALUES ('عبدالله', 90);\n\nتعديل سجل:\n\nUPDATE students SET grade = 95 WHERE id = 1;",
            ),
        ],
        "quiz": {
            "title": "اختبار SQL",
            "description": "أربعة أسئلة على الجداول والمفاتيح واستعلامات SQL.",
            "pass_mark": 60,
            "questions": [
                (
                    "أي أمر يستخرج البيانات من جدول؟",
                    ["SELECT", "INSERT", "UPDATE", "CREATE"],
                    0,
                ),
                (
                    "ما وظيفة المفتاح الأساسي Primary Key؟",
                    ["يميّز كل سجل بشكل فريد", "يحذف السجلات المكررة", "يربط جدولين", "يشفّر البيانات"],
                    0,
                ),
                (
                    "أي جملة تضيف سجلًا جديدًا؟",
                    [
                        "INSERT INTO students (name) VALUES ('سارة');",
                        "ADD ROW students ('سارة');",
                        "SELECT INTO students VALUES ('سارة');",
                        "UPDATE students SET name = 'سارة';",
                    ],
                    0,
                ),
                (
                    "ما الذي يفعله الشرط WHERE؟",
                    ["يحدد الصفوف التي تنطبق عليها الشروط", "يرتب النتائج", "يجمع النتائج", "ينشئ جدولًا جديدًا"],
                    0,
                ),
            ],
        },
    },
]


class Command(BaseCommand):
    help = "ينشئ بيانات تجريبية: دورتان ودروس واختبارات (وحسابات تجريبية اختياريًا)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--content-only",
            action="store_true",
            help="دورات ودروس واختبارات فقط، بدون حسابات تجريبية ولا نتائج (مناسب للنشر العام).",
        )

    def handle(self, *args, **options):
        content_only = options["content_only"]
        if Course.objects.exists():
            self.stdout.write("المحتوى موجود بالفعل — لم يتم التغيير.")
            return

        student = None if content_only else self._create_demo_users()
        created = self._create_content()
        self.stdout.write(f"تم إنشاء {len(created)} دورة مع دروسها واختباراتها.")

        if student is None:
            self.stdout.write("وضع المحتوى فقط: بدون حسابات تجريبية وبدون نتائج.")
            return

        self._create_demo_results(student, created)
        self.stdout.write("")
        self.stdout.write("تم إنشاء البيانات التجريبية.")
        self.stdout.write("المعلّم: teacher / teacher1234")
        self.stdout.write("الطالب: student / student1234")

    # ---------- حسابات تجريبية ----------
    def _create_demo_users(self):
        teacher, _ = User.objects.get_or_create(
            username="teacher",
            defaults={
                "first_name": "سارة عبد الرحمن",
                "email": "teacher@example.com",
                "is_staff": True,
                "is_superuser": True,
            },
        )
        teacher.is_staff = True
        teacher.is_superuser = True
        teacher.set_password("teacher1234")
        teacher.email = "teacher@example.com"
        teacher.save()
        Profile.objects.update_or_create(
            user=teacher, defaults={"phone": "01000000001", "email_verified": True}
        )

        student, _ = User.objects.get_or_create(
            username="student",
            defaults={"first_name": "عبدالله محمود", "email": "student@example.com"},
        )
        student.first_name = "عبدالله محمود"
        student.email = "student@example.com"
        student.set_password("student1234")
        student.save()
        Profile.objects.update_or_create(
            user=student, defaults={"phone": "01228681265", "email_verified": True}
        )
        return student

    # ---------- المحتوى ----------
    def _create_content(self):
        created = []
        for data in COURSES:
            course = Course.objects.create(
                title=data["title"],
                short_description=data["short_description"],
                description=data["description"],
                teacher_name=data["teacher_name"],
                is_published=True,
            )
            created.append(course)

            for order, (title, content) in enumerate(data["lessons"], start=1):
                Lesson.objects.create(course=course, title=title, content=content, order=order)

            quiz_data = data["quiz"]
            quiz = Quiz.objects.create(
                course=course,
                title=quiz_data["title"],
                description=quiz_data["description"],
                pass_mark=quiz_data["pass_mark"],
                is_published=True,
                order=1,
            )
            for order, (text, options_, correct_index) in enumerate(quiz_data["questions"], start=1):
                question = Question.objects.create(quiz=quiz, text=text, order=order)
                for choice_order, option in enumerate(options_, start=1):
                    Choice.objects.create(
                        question=question,
                        text=option,
                        is_correct=(choice_order - 1 == correct_index),
                        order=choice_order,
                    )
        return created

    # ---------- نتائج تجريبية ----------
    def _create_demo_results(self, student, created):
        now = timezone.now()
        for course in created:
            Enrollment.objects.get_or_create(student=student, course=course)

        python_course, db_course = created[0], created[1]
        python_quiz = python_course.quizzes.first()
        db_quiz = db_course.quizzes.first()

        for lesson in python_course.lessons.all():
            LessonProgress.objects.get_or_create(student=student, lesson=lesson)

        def make_attempt(quiz, correct_count, days_ago):
            questions = list(quiz.questions.prefetch_related("choices"))
            percent = round(correct_count * 100 / len(questions))
            attempt = Attempt.objects.create(
                student=student,
                quiz=quiz,
                score=correct_count,
                max_score=len(questions),
                percent=percent,
                passed=percent >= quiz.pass_mark,
                finished_at=now - timedelta(days=days_ago),
            )
            for i, question in enumerate(questions):
                choices = list(question.choices.all())
                correct = next(c for c in choices if c.is_correct)
                picked = correct if i < correct_count else choices[-1]
                Answer.objects.create(attempt=attempt, question=question, choice=picked)
            return attempt

        make_attempt(python_quiz, 3, 5)
        make_attempt(python_quiz, 4, 2)
        make_attempt(db_quiz, 1, 1)

        for lesson in db_course.lessons.all()[:2]:
            LessonProgress.objects.get_or_create(student=student, lesson=lesson)
