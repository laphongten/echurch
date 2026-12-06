"""Internal age-cycle ledger. No HTTP mutation or scheduler entry point."""
from datetime import timedelta
import hashlib
import json

from django.core.exceptions import ValidationError
from django.db import connection
from django.utils import timezone

from .models import AgeCandidate, AgeCycle, AgeMove, PersonVersion, Tenant


def lock_age_configuration(tenant_id):
    """Serialize schedule, projection and configuration edits in tenant scope."""
    if not connection.in_atomic_block:
        raise ValidationError("Cần transaction của Hội Thánh.")
    Tenant.objects.select_for_update(no_key=True).get(pk=tenant_id)


def guard_age_edit(tenant_id):
    lock_age_configuration(tenant_id)
    if AgeCycle.objects.filter(tenant_id=tenant_id,state="scheduled",
            cutoff_date__lt=timezone.localdate()).exists():
        raise ValidationError("Kỳ đã qua ngày giới hạn; cần chốt cấu hình kỳ trước khi chỉnh sửa.")


def version_proof(tenant_id, cycle, version):
    from .departments import version_snapshot
    return hashlib.sha256(json.dumps([cycle.pk,cycle.notice_date.isoformat(),
        cycle.cutoff_date.isoformat(),version.pk,version_snapshot(tenant_id,version)],
        sort_keys=True).encode()).hexdigest()


def begin_cycle(tenant_id, cycle_id):
    """Internal transition only; promote the exact previously projected version.

    No membership change here. Person-level processing must recheck current
    source and reject conflicting history before recording any move.
    """
    from .departments import coverage, version_for
    lock_age_configuration(tenant_id)
    cycle=AgeCycle.objects.select_for_update().filter(tenant_id=tenant_id,pk=cycle_id).first()
    if cycle is None:
        raise ValidationError("Không tìm thấy kỳ Tiễn–Đón.")
    effective=cycle.cutoff_date+timedelta(days=1)
    if timezone.localdate()<effective or cycle.state=="completed":
        raise ValidationError("Chưa đến kỳ thực thi hoặc kỳ đã kết thúc.")
    if cycle.state=="running":
        return cycle.rule_version_id
    version=version_for(tenant_id,"draft") or version_for(tenant_id,"current")
    if not coverage(tenant_id,version) or not cycle.previewed_on or not (
            cycle.notice_date<=cycle.previewed_on<=cycle.cutoff_date) or (
            cycle.preview_digest!=version_proof(tenant_id,cycle,version)):
        raise ValidationError("Cấu hình kỳ chưa được lập dự kiến hợp lệ hoặc đã thay đổi.")
    current=version_for(tenant_id,"current")
    if current and current.effective_on>effective:
        raise ValidationError("Cấu hình hiện hành phát sinh sau kỳ; cần rà soát.")
    if version.state=="draft":
        if current:
            current.state="retired"
            current.save(update_fields=["state"])
        version.state,version.effective_on="current",effective
        version.save(update_fields=["state","effective_on"])
    cycle.state,cycle.rule_version="running",version
    cycle.save(update_fields=["state","rule_version"])
    return version.pk


def refresh_candidates(tenant_id, cycle_id):
    """Persist the current scheduled projection without touching membership.

    Only the internal tenant job may invoke this service. Repeated refreshes
    reconcile provisional rows; actual outcomes must never be removed.
    """
    from .departments import impact_rows, version_for
    lock_age_configuration(tenant_id)
    cycle=AgeCycle.objects.select_for_update().filter(tenant_id=tenant_id,pk=cycle_id).first()
    today=timezone.localdate()
    if cycle is None or cycle.state!="scheduled" or not cycle.notice_date<=today<=cycle.cutoff_date:
        raise ValidationError("Không trong thời gian lập danh sách dự kiến của kỳ.")
    if AgeMove.objects.filter(tenant_id=tenant_id,candidate__cycle=cycle).exists():
        raise ValidationError("Kỳ đã có kết quả thực tế; không ghi đè dự kiến.")
    version=version_for(tenant_id,"draft") or version_for(tenant_id,"current")
    rows,counts=impact_rows(tenant_id,version,cycle.cutoff_date,include_unchanged=True)
    retained=[]
    fields=("source_department_id","target_department_id","source_subgroup_id","target_subgroup_id","warning")
    for row in rows:
        candidate,_=AgeCandidate.objects.update_or_create(tenant_id=tenant_id,cycle=cycle,
            person_id=row["person_id"],kind=row["relation_kind"],
            defaults={key:row[key] for key in fields})
        retained.append(candidate.pk)
    # Only obsolete provisional projections; no outcome or person history.
    AgeCandidate.objects.filter(tenant_id=tenant_id,cycle=cycle).exclude(pk__in=retained).delete()
    cycle.preview_digest=version_proof(tenant_id,cycle,version)
    cycle.previewed_on=today
    cycle.save(update_fields=["preview_digest","previewed_on"])
    return {"version_id":version.pk,"counts":counts,"candidate_count":len(retained)}



def recheck_person(tenant_id, cycle_id, person_id):
    """Internal, read-only decision using the bound rules and cutoff age.

    Do not reuse stale projected destinations. A later history event requires
    review rather than inserting an earlier periodic move. The eventual writer
    must call this inside its own atomic tenant transaction and serialize with
    other person mutations; this helper does not authorize a write.
    """
    from .departments import impact_rows
    from .models import Person, MemberState, PersonCapacity, BnMembership, SubgroupMembership
    lock_age_configuration(tenant_id)
    cycle=AgeCycle.objects.select_for_update().filter(tenant_id=tenant_id,pk=cycle_id).first()
    if cycle is None or cycle.state!="running" or timezone.localdate()<=cycle.cutoff_date or not cycle.rule_version_id:
        raise ValidationError("Kỳ chưa sẵn sàng thực thi Tiễn–Đón.")
    person=Person.objects.select_for_update(no_key=True).filter(tenant_id=tenant_id,pk=person_id).first()
    if person is None:
        raise ValidationError("Không tìm thấy hồ sơ trong Hội Thánh.")
    state=MemberState.objects.filter(tenant_id=tenant_id,person=person,valid_to__isnull=True,state="active").exists()
    official=PersonCapacity.objects.filter(tenant_id=tenant_id,person=person,valid_to__isnull=True,kind="official").exists()
    if not state or not official:
        return {"status":"exception","reason":"Không còn là Tín Hữu chính thức đang sinh hoạt.","rows":[]}
    if PersonVersion.objects.filter(tenant_id=tenant_id,person=person,effective_on__gt=cycle.cutoff_date).exists():
        return {"status":"exception","reason":"Hồ sơ có lịch sử sau ngày giới hạn; cần rà soát.","rows":[]}
    for model in (MemberState,PersonCapacity,BnMembership,SubgroupMembership):
        from django.db.models import Q
        if model.objects.filter(tenant_id=tenant_id,person=person).filter(
                Q(valid_from__gt=cycle.cutoff_date)|Q(valid_to__gt=cycle.cutoff_date)).exists():
            return {"status":"exception","reason":"Quan hệ thay đổi sau ngày giới hạn; cần rà soát.","rows":[]}
    if cycle.preview_digest!=version_proof(tenant_id,cycle,cycle.rule_version):
        raise ValidationError("Phiên bản quy tắc của kỳ không còn khớp dự kiến.")
    rows,_=impact_rows(tenant_id,cycle.rule_version,cycle.cutoff_date,
        include_unchanged=True,person_id=person.pk)
    if not rows:
        return {"status":"exception","reason":"Không xác định được nguồn đủ điều kiện.","rows":[]}
    return {"status":"ready","reason":"","rows":rows}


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
