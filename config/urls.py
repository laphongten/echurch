"""MVP routes. The legacy Django admin is not a public authentication path."""
from django.urls import path

from accounts import views
from tenancy import organization_views

urlpatterns = [
    path("", views.home, name="home"),
    path("settings/church/", organization_views.church_profile, name="church_profile"),
    path("settings/organization/", organization_views.units, name="org_units"),
    path("settings/organization/create/<str:kind>/", organization_views.unit_create, name="org_unit_create"),
    path("settings/organization/<int:unit_id>/", organization_views.unit_detail, name="org_unit_detail"),
    path("platform/login/", views.login, {"platform": True}, name="platform_login"),
    path("platform/2fa/", views.factor, {"platform": True}, name="platform_factor"),
    path("platform/", views.platform_home, name="platform_home"),
    path("platform/registrations/", views.platform_registrations, name="platform_registrations"),
    path("platform/recovery/", views.platform_recovery_list, name="platform_recovery_list"),
    path("platform/recovery/<uuid:request_id>/", views.platform_recovery_detail, name="platform_recovery_detail"),
    path("platform/registrations/<uuid:request_id>/", views.platform_registration_detail, name="platform_registration_detail"),
    path("platform/evidence/<str:kind>/<uuid:request_id>/<int:evidence_id>/", views.platform_evidence, name="platform_evidence"),
    path("platform/evidence/<str:kind>/<uuid:request_id>/<int:evidence_id>/download/", views.platform_evidence_download, name="platform_evidence_download"),
    path("auth/register/", views.register, name="register"),
    path("auth/verify/", views.verify, name="verify"),
    path("auth/login/", views.login, name="login"),
    path("auth/2fa/", views.factor, name="factor"),
    path("auth/logout/", views.sign_out, name="logout"),
    path("auth/logout-all/", views.sign_out_all, name="logout_all"),
    path("auth/reset/", views.request_reset, name="reset_request"),
    path("auth/reset/confirm/", views.reset_confirm, name="reset_confirm"),
    path("auth/profile/", views.profile, name="profile"),
    path("auth/2fa/enroll/", views.optional_factor, name="optional_factor"),
    path("auth/password/", views.change_password, name="change_password"),
    path("auth/invite/", views.accept_invite, name="accept_invite"),
    path("auth/recovery-enroll/", views.recovery_enrollment, name="recovery_enrollment"),
    path("settings/access/", views.access_overview, name="access_overview"),
    path("settings/access/groups/create/", views.group_create, name="group_create"),
    path("settings/access/groups/business/", views.business_group_create, name="business_group_create"),
    path("settings/access/audit/", views.access_audit, name="access_audit"),
    path("settings/access/groups/<int:group_id>/edit/", views.group_edit, name="group_edit"),
    path("settings/access/invite/", views.invite_user, name="invite_user"),
    path("settings/access/invitations/<int:invite_id>/revoke/", views.invite_revoke, name="invite_revoke"),
    path("settings/access/grant/", views.grant_existing, name="grant_existing"),
    path("settings/access/grants/<int:grant_id>/edit/", views.grant_edit, name="grant_edit"),
    path("settings/access/members/<int:member_id>/disable/", views.member_disable, name="member_disable"),
    path("settings/access/members/<int:member_id>/reactivate/", views.member_reactivate, name="member_reactivate"),
    path("settings/access/grants/<int:grant_id>/revoke/", views.grant_revoke, name="grant_revoke"),
    path("settings/access/grants/<int:grant_id>/handover/", views.grant_handover, name="grant_handover"),
]

handler403 = "accounts.views.permission_denied"
