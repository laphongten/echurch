"""MVP routes. The legacy Django admin is not a public authentication path."""
from django.urls import path
from django.views.generic import TemplateView
from django.conf import settings
from datetime import date
from django.utils import timezone

from accounts import member_settings, member_movements
from accounts import views, home_views, member_statistics
from finance import views as finance_views
from finance import report_views
from finance import entry_views, receipt_views

from finance import period_views

from finance import adjustment_views

from finance import transfer_views, transfer_receipt_views

class LegalNoticeView(TemplateView):
    http_method_names = ["get", "head", "options"]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        notice = settings.ECHURCH_LEGAL_NOTICE
        complete = all(notice.get(key, "").strip() for key in (
            "operator", "contact", "mail_provider", "effective_date"
        ))
        try:
            effective = date.fromisoformat(notice.get("effective_date", ""))
        except ValueError:
            effective = None
        published = bool(settings.ECHURCH_LEGAL_PUBLISHED and complete
                         and effective and effective <= timezone.localdate())
        context["legal_published"] = published
        context["legal_notice"] = notice if published else {}
        return context


urlpatterns = [
    path("finance/funds/<int:fund_id>/transfer/<int:transfer_id>/receipts/", transfer_receipt_views.list_view, name="finance_transfer_receipts"),
    path("finance/funds/<int:fund_id>/transfer/<int:transfer_id>/receipts/change/", transfer_receipt_views.change_view, name="finance_transfer_receipt_change"),
    path("finance/funds/<int:fund_id>/transfer/<int:transfer_id>/receipts/<int:receipt_id>/", transfer_receipt_views.file_view, name="finance_transfer_receipt_file"),
    path("finance/funds/<int:fund_id>/transfer/<int:transfer_id>/<str:operation>/", transfer_views.transfer_correct, name="finance_transfer_correct"),
    path("finance/funds/<int:fund_id>/settlement/reprocess/", transfer_views.season_reprocess, name="finance_season_reprocess"),
    path("finance/funds/<int:fund_id>/unit-settlement/<str:operation>/", transfer_views.unit_settlement_change, name="finance_unit_settlement"),
    path("finance/transfers/", transfer_views.transfer_funds, name="finance_transfer_funds"),
    path("finance/funds/<int:fund_id>/transfer/<str:operation>/", transfer_views.transfer_change, name="finance_transfer_change"),
    path("finance/funds/<int:fund_id>/settlement/saved/", transfer_views.settlement_saved, name="finance_settlement_saved"),
    path("finance/adjustments/", adjustment_views.adjustment_funds, name="finance_adjustment_funds"),
    path("finance/funds/<int:fund_id>/adjustments/new/", adjustment_views.adjustment_change, name="finance_adjustment_change"),
    path("finance/funds/<int:fund_id>/adjustments/saved/", adjustment_views.adjustment_saved, name="finance_adjustment_saved"),
    path("finance/periods/", period_views.period_funds, name="finance_period_funds"),
    path("finance/funds/<int:fund_id>/correction/periods/<str:operation>/", period_views.period_change, {"unit_correction": True}, name="finance_unit_period_change"),
    path("finance/funds/<int:fund_id>/periods/<str:operation>/", period_views.period_change, name="finance_period_change"),
    path("finance/entries/", entry_views.entry_funds, name="finance_entry_funds"),
    path("finance/funds/<int:fund_id>/entries/create/<str:kind>/", entry_views.entry_create_view, name="finance_entry_create"),
    path("finance/funds/<int:fund_id>/entries/saved/", entry_views.entry_saved_view, name="finance_entry_saved"),
    path("finance/funds/<int:fund_id>/entries/<int:entry_id>/", entry_views.entry_detail_view, name="finance_entry_detail"),
    path("finance/funds/<int:fund_id>/entries/<int:entry_id>/history/", entry_views.entry_history_view, name="finance_entry_history"),
    path("finance/funds/<int:fund_id>/entries/<int:entry_id>/receipts/", receipt_views.receipts_view, name="finance_receipts"),
    path("finance/funds/<int:fund_id>/entries/<int:entry_id>/receipts/change/", receipt_views.receipt_change_view, name="finance_receipt_change"),
    path("finance/funds/<int:fund_id>/entries/<int:entry_id>/receipts/<int:receipt_id>/", receipt_views.receipt_file_view, name="finance_receipt_file"),
    path("finance/funds/<int:fund_id>/correction/entries/<int:entry_id>/<str:operation>/", entry_views.entry_change_view, {"unit_correction": True}, name="finance_unit_entry_change"),
    path("finance/funds/<int:fund_id>/entries/<int:entry_id>/<str:operation>/", entry_views.entry_change_view, name="finance_entry_change"),
    path("finance/funds/", report_views.overview_view, name="finance_overview"),
    path("finance/funds/export/", report_views.overview_export_view, name="finance_overview_export"),
    path("finance/funds/<int:fund_id>/", report_views.fund_view, name="finance_fund_report"),
    path("finance/funds/<int:fund_id>/export/", report_views.fund_export_view, name="finance_fund_export"),
    path("settings/finance/", finance_views.finance_settings, name="finance_settings"),
    path("settings/finance/season/create/", finance_views.finance_season_create, name="finance_season_create"),
    path("settings/finance/<int:fund_id>/<str:operation>/", finance_views.finance_setup_change, name="finance_setup_change"),
    path("settings/finance/<int:fund_id>/<str:operation>/<int:category_id>/", finance_views.finance_setup_change, name="finance_category_change"),
    path("ministry/", views.ministry_view, name="ministry"),
    path("leadership/", views.leadership_view, name="leadership"),
    path("people/", views.people_list, name="people_list"),
    path("people/statistics/", member_statistics.member_statistics, name="member_statistics"),
    path("people/settings/", member_settings.member_settings, name="member_settings"),
    path("people/changes/baptism/", member_movements.member_baptism, name="member_baptism"),
    path("people/changes/detail/<int:record_id>/", member_movements.movement_detail, name="movement_detail"),
    path("people/changes/record/<str:event>/<int:record_id>/", member_movements.movement_form, name="movement_edit"),
    path("people/changes/record/<str:event>/", member_movements.movement_form, name="movement_form"),
    path("people/changes/lookup/<str:event>/", member_movements.movement_lookup, name="movement_lookup"),
    path("people/lookup/", member_movements.member_lookup, name="member_lookup"),
    path("people/changes/", home_views.home_changes, name="home_changes"),
    path("people/families/", views.families_view, name="families"),
    path("people/families/create/", views.family_edit_view, name="family_create"),
    path("people/families/<int:family_id>/", views.family_detail_view, name="family_detail"),
    path("people/families/<int:family_id>/edit/", views.family_edit_view, name="family_edit"),
    path("people/families/<int:family_id>/transfer/", views.family_transfer_view, name="family_transfer"),
    path("people/families/<int:family_id>/split/", views.family_split_view, name="family_split"),
    path("people/<int:person_id>/family/create/", views.family_edit_view, name="family_create_from_person"),
    path("people/export/", views.people_export, name="people_export"),
    path("people/import/", views.people_import, name="people_import"),
    path("people/import/template/", views.people_import_template, name="people_import_template"),
    path("people/chi-phai/history/<int:branch_id>/", views.cp_history_list_view, name="cp_history_list"),
    path("people/chi-phai/scope/<int:branch_id>/", views.scoped_cp_move, name="scoped_cp_move"),
    path("people/chi-phai/bulk/", views.people_chi_phai_bulk, name="people_chi_phai_bulk"),
    path("people/create/", views.person_create, name="person_create"),
    path("people/external/", views.external_people_view, name="external_people"),
    path("people/external/create/", views.external_person_form, name="external_create"),
    path("people/external/<int:person_id>/edit/", views.external_person_form, name="external_edit"),
    path("people/external/<int:person_id>/promote/", views.external_promote_view, name="external_promote"),
    path("people/<int:person_id>/", views.person_detail_view, name="person_detail"),
    path("people/<int:person_id>/merge/", views.person_merge_candidates, name="person_merge_candidates"),
    path("people/<int:person_id>/mistaken/", views.person_mistaken_view, name="person_mistaken"),
    path("people/<int:person_id>/merge/<int:duplicate_id>/", views.person_merge_confirm, name="person_merge_confirm"),
    path("people/<int:person_id>/edit/<str:group>/", views.person_edit, name="person_edit"),
    path("people/<int:person_id>/chi-phai/", views.person_chi_phai, name="person_chi_phai"),
    path("people/<int:person_id>/demote/", views.person_demote_view, name="person_demote"),
    path("people/<int:person_id>/history/", views.person_history_view, name="person_history"),
    path("units/departments/create/", views.department_create, name="department_create"),
    path("units/departments/<int:department_id>/", views.department_detail_view, name="department_detail"),
    path("units/departments/<int:department_id>/members/", views.department_members_view, name="department_members"),
    path("units/departments/<int:department_id>/members/export/", views.department_members_export, name="department_members_export"),
    path("units/departments/<int:department_id>/members/history/", views.department_history_list, name="department_history_list"),
    path("units/departments/<int:department_id>/members/<int:person_id>/history/", views.department_member_history, name="department_member_history"),
    path("units/departments/<int:department_id>/designate-women/", views.department_designate_women, name="department_designate_women"),
    path("units/departments/<int:department_id>/women-members/", views.department_women_members, name="department_women_members"),
    path("units/departments/<int:department_id>/members/<int:person_id>/group/", views.department_group_move, name="department_group_move"),
    path("units/departments/<int:department_id>/subgroups/create/", views.subgroup_create, name="subgroup_create"),
    path("units/departments/<int:department_id>/subgroups/<int:subgroup_id>/rename/", views.subgroup_rename, name="subgroup_rename"),
    path("units/departments/<int:department_id>/age/", views.department_age, name="department_age"),
    path("units/departments/<int:department_id>/age/retire/", views.department_age_retire, name="department_age_retire"),
    path("units/departments/<int:department_id>/subgroups/<int:subgroup_id>/age/retire/", views.department_age_retire, name="subgroup_age_retire"),
    path("units/departments/<int:department_id>/subgroups/<int:subgroup_id>/age/", views.department_age, name="subgroup_age"),
    path("settings/age/", views.age_overview, name="age_overview"),
    path("age/history/", views.church_age_history, name="church_age_history"),
    path("reports/leadership/", views.reports_leadership_detail_view, name="reports_leadership_detail"),
    path("reports/membership/", views.reports_membership_detail_view, name="reports_membership_detail"),
    path("reports/", views.reports_view, name="reports"),
    path("reports/export/", views.reports_export_view, name="reports_export"),
    path("reports/family/", views.reports_family_detail_view, name="reports_family_detail"),
    path("reports/population/", views.reports_population_detail_view, name="reports_population_detail"),
    path("reports/base/", views.reports_base_detail_view, name="reports_base_detail"),
    path("", home_views.home, name="home"),
    path("home/profile/", home_views.home_profile, name="home_profile"),
    path("home/work/", home_views.home_work, name="home_work"),
    path("home/work/<slug:key>/", home_views.home_work_detail, name="home_work_detail"),
    path("home/activity/<int:event_id>/", home_views.home_activity_detail, name="home_activity_detail"),
    path("settings/church/", views.church_profile, name="church_profile"),
    path("files/images/<uuid:key>/", views.private_image_download, name="private_image_download"),
    path("files/images/edit/<str:kind>/", views.private_image_edit, name="private_image_edit"),
    path("files/images/person/<int:person_id>/", views.private_image_edit, {"kind":"person_photo"}, name="person_photo_edit"),
    path("units/", views.organization_units, name="organization_units"),
    path("units/create/<str:kind>/", views.organization_unit_create, name="organization_unit_create"),
    path("units/<int:unit_id>/", views.organization_unit_detail, name="organization_unit_detail"),
    path("units/<int:unit_id>/disable/", views.organization_disable, name="organization_unit_disable"),
    path("units/<int:unit_id>/delete-unused/", views.organization_delete_unused, name="organization_delete_unused"),
    path("units/departments/<int:unit_id>/subgroups/<int:subgroup_id>/disable/", views.organization_disable, name="subgroup_disable"),
    path("units/<int:unit_id>/leadership/", views.unit_leadership_view, name="unit_leadership"),
    path("units/<int:unit_id>/attendance/", views.base_members_view, name="base_members"),
    path("units/<int:unit_id>/attendance/export/", views.base_members_export, name="base_members_export"),
    path("units/<int:unit_id>/attendance/external/<int:person_id>/", views.base_external_detail, name="base_external_detail"),
    path("units/<int:unit_id>/attendance/manage/", views.base_attendance_view, name="base_attendance"),
    path("units/<int:unit_id>/attendance/external/create/", views.external_person_form, name="base_external_create"),
    path("units/<int:unit_id>/attendance/external/<int:person_id>/edit/", views.external_person_form, name="base_external_edit"),
    path("units/<int:unit_id>/attendance/history/", views.base_closed_history_list, name="base_closed_history_list"),
    path("units/<int:unit_id>/attendance/<int:person_id>/history/", views.base_history_view, name="base_history"),
    path("platform/login/", views.login, {"platform": True}, name="platform_login"),
    path("platform/2fa/", views.factor, {"platform": True}, name="platform_factor"),
    path("platform/", views.platform_home, name="platform_home"),
    path("platform/registrations/", views.platform_registrations, name="platform_registrations"),
    path("platform/recovery/", views.platform_recovery_list, name="platform_recovery_list"),
    path("platform/recovery/<uuid:request_id>/", views.platform_recovery_detail, name="platform_recovery_detail"),
    path("platform/registrations/<uuid:request_id>/", views.platform_registration_detail, name="platform_registration_detail"),
    path("platform/evidence/<str:kind>/<uuid:request_id>/<int:evidence_id>/", views.platform_evidence, name="platform_evidence"),
    path("platform/evidence/<str:kind>/<uuid:request_id>/<int:evidence_id>/download/", views.platform_evidence_download, name="platform_evidence_download"),
    path("privacy/", LegalNoticeView.as_view(template_name="accounts/privacy.html"), name="privacy_policy"),
    path("terms/", LegalNoticeView.as_view(template_name="accounts/terms.html"), name="terms_of_use"),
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
    path("settings/access/members/<int:member_id>/person-link/", views.account_person_link_view, name="account_person_link"),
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
