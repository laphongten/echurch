"""MVP routes. The legacy Django admin is not a public authentication path."""
from django.urls import path

from accounts import views

urlpatterns = [
    path("", views.home, name="home"),
    path("auth/register/", views.register, name="register"),
    path("auth/verify/", views.verify, name="verify"),
    path("auth/login/", views.login, name="login"),
    path("auth/2fa/", views.factor, name="factor"),
    path("auth/logout/", views.sign_out, name="logout"),
    path("settings/access/", views.access_overview, name="access_overview"),
]
