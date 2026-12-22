from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("signup/", views.signup, name="signup"),
    path("login/", views.MinbarLoginView.as_view(), name="login"),
    path("logout/", views.MinbarLogoutView.as_view(), name="logout"),
    path("verify/", views.verify_email, name="verify_email"),
    path("verify/resend/", views.resend_code, name="resend_code"),
    path("password-reset/", views.password_reset_request, name="password_reset_request"),
    path("password-reset/code/", views.password_reset_verify, name="password_reset_verify"),
    path("password-reset/resend/", views.password_reset_resend, name="password_reset_resend"),
    path("password-reset/new/", views.password_reset_set, name="password_reset_set"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("courses/<str:slug>/", views.course_detail, name="course_detail"),
    path("courses/<str:slug>/enroll/", views.enroll, name="enroll"),
    path("lessons/<int:lesson_id>/", views.lesson_view, name="lesson"),
    path("quizzes/<int:quiz_id>/", views.quiz_take, name="quiz_take"),
    path("attempts/<int:attempt_id>/", views.quiz_result, name="quiz_result"),
    path("attempts/<int:attempt_id>/takeover/", views.attempt_takeover, name="attempt_takeover"),
    path("attempts/<int:attempt_id>/hello/", views.attempt_hello, name="attempt_hello"),
    path("attempts/<int:attempt_id>/ping/", views.attempt_ping, name="attempt_ping"),
    path("attempts/<int:attempt_id>/violation/", views.attempt_violation, name="attempt_violation"),
    path("teacher/", views.teacher_panel, name="teacher_panel"),
]
