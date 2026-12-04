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
    path("auth/logout-all/", views.sign_out_all, name="logout_all"),
    path("auth/reset/", views.request_reset, name="reset_request"),
    path("auth/reset/confirm/", views.reset_confirm, name="reset_confirm"),
    path("auth/profile/", views.profile, name="profile"),
    path("auth/password/", views.change_password, name="change_password"),
    path("settings/access/", views.access_overview, name="access_overview"),
    path("settings/access/grant/", views.grant_existing, name="grant_existing"),
    path("settings/access/grants/<int:grant_id>/revoke/", views.grant_revoke, name="grant_revoke"),
]
