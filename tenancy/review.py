"""Manual review of exceptional new-church registration only.

Reviewers attest to verified external evidence, not uploaded identity
documents. Optional supplementary images use the separate private evidence
service. References are separated from append-only outcome history.
No action here attaches a requester to an existing church.
"""
import json

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection

from accounts.platform import platform_access
from accounts.models import User
from .context import tenant_transaction
from .models import Registration, RegistrationEvidence, RegistrationReview
from .registration import _bootstrap, reserve_tenant_id, Activation


def review_registration(raw, request_id, *, approve, reason, evidence_kind="", evidence_reference="",
                        independent_channel="", verified=False, unresolved_dispute=False):
    reason = reason.strip()
    evidence_reference = evidence_reference.strip()
    independent_channel = independent_channel.strip()
    if not reason or len(reason) > 1000:
        raise ValidationError("Cần ghi rõ lý do và kết quả xác minh.")
    has_evidence = bool(evidence_kind or evidence_reference or independent_channel)
    valid_evidence = evidence_kind in {"appointment", "confirmation"} and evidence_reference and independent_channel
    if has_evidence and not valid_evidence:
        raise ValidationError("Cần đủ loại, tham chiếu và kênh đối chiếu của căn cứ.")
    if approve and (not verified or unresolved_dispute or not valid_evidence):
        raise ValidationError("Chưa đủ căn cứ xác minh Hội Thánh mới hợp lệ.")
    if len(evidence_reference) > 500 or len(independent_channel) > 500:
        raise ValidationError("Chỉ ghi tham chiếu tối thiểu cần thiết.")
    new_id = reserve_tenant_id()
    with tenant_transaction(new_id):
        with platform_access(raw, "platform.registration.review") as (reviewer, _, _, _):
            registration = Registration.objects.filter(request_id=request_id, state=Registration.State.REVIEW).first()
            if not registration or registration.account_id == reviewer.pk:
                raise PermissionDenied()
            applicant = User.objects.select_for_update().get(pk=registration.account_id)
            registration = Registration.objects.select_for_update().get(pk=registration.pk)
            if registration.state != Registration.State.REVIEW:
                raise PermissionDenied()
            if approve and (not applicant.email_is_verified or applicant.active_tenant_id
                            or applicant.account_state == User.State.DISABLED):
                raise ValidationError("Tài khoản đăng ký chưa đủ điều kiện.")
            key = json.dumps([registration.normalized_name, registration.normalized_address], ensure_ascii=False)
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [key])
            review = RegistrationReview.objects.create(registration=registration, reviewer=reviewer,
                outcome="approved" if approve else "pending", reason=reason)
            if valid_evidence:
                RegistrationEvidence.objects.create(review=review, kind=evidence_kind,
                    reference=evidence_reference, independent_channel=independent_channel, hold=unresolved_dispute)
            if approve:
                return _bootstrap(registration, applicant, new_id)
            return Activation(Registration.State.REVIEW)
