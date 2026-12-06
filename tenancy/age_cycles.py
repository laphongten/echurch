"""Internal age-cycle ledger. No HTTP mutation or scheduler entry point."""
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import connection
from django.utils import timezone

from .models import AgeCandidate, AgeCycle, AgeMove, PersonVersion


def record_outcome(tenant_id, candidate_id, result, *, event_id=None, reason=""):
    """Call inside the same trusted tenant transaction as the membership move.

    A successful or otherwise terminal result is immutable via this service.
    A failed attempt can be retried. RLS and composite FKs protect tenant
    boundaries; verify the success event belongs to this exact person/cutoff.
    """
    if not connection.in_atomic_block:
        raise ValidationError("Kết quả Tiễn–Đón cần transaction của Hội Thánh.")
    if result not in ("success","unchanged","exception","error"):
        raise ValidationError("Kết quả Tiễn–Đón không hợp lệ.")
    candidate=AgeCandidate.objects.filter(tenant_id=tenant_id,pk=candidate_id).first()
    if candidate is None:
        raise ValidationError("Không tìm thấy dự kiến Tiễn–Đón.")
    # Lock cycle before candidate consistently; do not race cycle completion.
    cycle=AgeCycle.objects.select_for_update().get(tenant_id=tenant_id,pk=candidate.cycle_id)
    candidate=AgeCandidate.objects.select_for_update().get(tenant_id=tenant_id,pk=candidate_id,cycle=cycle)
    effective=cycle.cutoff_date+timedelta(days=1)
    if cycle.state!="running" or timezone.localdate()<effective:
        raise ValidationError("Chưa đến kỳ thực thi Tiễn–Đón hoặc kỳ đã kết thúc.")
    if result=="success":
        if not PersonVersion.objects.filter(tenant_id=tenant_id,pk=event_id,person_id=candidate.person_id,
            effective_on=effective,action="age.move").exists():
            raise ValidationError("Thiếu lịch sử chuyển Ban hợp lệ của kỳ.")
    elif event_id is not None:
        raise ValidationError("Chỉ kết quả chuyển thành công được gắn lịch sử chuyển.")
    current=AgeMove.objects.select_for_update().filter(tenant_id=tenant_id,candidate=candidate).first()
    if current and current.result!="error":
        if (current.result,current.event_id)!=(result,event_id):
            raise ValidationError("Kết quả kỳ đã ghi nhận; không ghi đè.")
        return current.pk
    if current is None:
        current=AgeMove.objects.create(tenant_id=tenant_id,candidate=candidate,result=result,event_id=event_id,reason=reason)
    else:
        current.result,current.event_id,current.reason=result,event_id,reason
        current.save(update_fields=["result","event","reason","updated_at"])
    return current.pk
