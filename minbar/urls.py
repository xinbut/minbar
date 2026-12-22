import os

from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("core.urls")),
]

if os.environ.get("MINBAR_DEMO_LOGIN"):
    from core.views import demo_login

    urlpatterns += [path("__demo-login/", demo_login)]
