"""Internal age-cycle ledger and tenant job service. No HTTP mutation."""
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
    from .departments import version_proof_payload
    return hashlib.sha256(json.dumps([cycle.pk,cycle.notice_date.isoformat(),
        cycle.cutoff_date.isoformat(),version.pk,version_proof_payload(tenant_id,version)],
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

def system_age_actor():
    """Dedicated disabled audit identity; never use a human or grant session access."""
    from django.contrib.auth import get_user_model
    from django.contrib.auth.hashers import make_password
    from django.core.exceptions import PermissionDenied
    User=get_user_model()
    actor,_=User.objects.get_or_create(username="!echurch:age-worker",defaults={
        "password":make_password(None),"is_active":False,"account_state":"disabled",
        "display_name":"Hệ thống Tiễn–Đón"})
    from accounts.models import AuthSession, AuthChallenge, TotpDevice, PlatformGrant
    from .models import TenantAccount
    if (actor.is_active or actor.account_state!="disabled" or actor.has_usable_password()
            or actor.is_staff or actor.is_superuser or actor.email or actor.active_tenant_id
            or actor.email_normalized or actor.verified_email or actor.verified_at
            or AuthSession.objects.filter(account=actor).exists()
            or AuthChallenge.objects.filter(account=actor).exists()
            or TotpDevice.objects.filter(account=actor).exists()
            or PlatformGrant.objects.filter(account=actor).exists()
            or TenantAccount.objects.filter(account=actor).exists()):
        raise PermissionDenied("Danh tính hệ thống Tiễn–Đón không hợp lệ.")
    return actor.pk


def execute_person(tenant_id, cycle_id, person_id):
    """Internal worker entry, no HTTP or user-supplied actor.

    Own the tenant transaction: membership, history, warnings and ledger
    commit together, or roll back together. Tenant lock serializes with
    resolved_session writers. A retry never appends another history event.
    """
    from .context import tenant_transaction
    from .models import (AuditEvent, BnMembership, SubgroupMembership,
        UnitOfficeAssignment, UnitOfficeWarning, Person)
    from .people import close_period, next_position
    from .unit_offices import record_unit_warnings
    from django.core.exceptions import PermissionDenied
    with tenant_transaction(tenant_id):
        lock_age_configuration(tenant_id)
        if not Tenant.objects.filter(pk=tenant_id,state=Tenant.State.ACTIVE).exists():
            raise PermissionDenied("Hội Thánh không hoạt động.")
        cycle=AgeCycle.objects.select_for_update().filter(tenant_id=tenant_id,pk=cycle_id).first()
        if cycle is None or cycle.state!="running" or timezone.localdate()<=cycle.cutoff_date:
            raise ValidationError("Kỳ chưa sẵn sàng thực thi Tiễn–Đón.")
        existing=list(AgeCandidate.objects.select_for_update().filter(
            tenant_id=tenant_id,cycle=cycle,person_id=person_id))
        outcomes={m.candidate_id:m for m in AgeMove.objects.filter(
            tenant_id=tenant_id,candidate__in=existing)}
        terminal={key:m for key,m in outcomes.items() if m.result!="error"}
        if terminal:
            if len(terminal)!=len(existing):
                raise ValidationError("Kết quả người trong kỳ không đồng nhất; cần rà soát.")
            return {row.kind:terminal[row.pk].pk for row in existing}
        check=recheck_person(tenant_id,cycle_id,person_id)
        if check["status"]!="ready":
            if not existing:
                # A person outside the projected roster may have appeared after cutoff.
                existing=[AgeCandidate.objects.create(tenant_id=tenant_id,cycle=cycle,
                    person_id=person_id,kind="primary",warning=check["reason"])]
            return {row.kind:record_outcome(tenant_id,row.pk,"exception",reason=check["reason"])
                for row in existing}
        fields=("source_department_id","target_department_id","source_subgroup_id","target_subgroup_id","warning")
        results={}
        changes=[]
        for row in check["rows"]:
            candidate,_=AgeCandidate.objects.update_or_create(tenant_id=tenant_id,cycle=cycle,
                person_id=person_id,kind=row["relation_kind"],
                defaults={key:row[key] for key in fields})
            kind=candidate.kind
            old,new=row["source_department_id"],row["target_department_id"]
            og,ng=row["source_subgroup_id"],row["target_subgroup_id"]
            if (old,og)==(new,ng):
                results[kind]=record_outcome(tenant_id,candidate.pk,
                    "exception" if row["warning"] else "unchanged",reason=row["warning"])
            else:
                changes.append((candidate,row))
        kinds={row["relation_kind"] for row in check["rows"]}
        for candidate in existing:
            if candidate.kind not in kinds:
                results[candidate.kind]=record_outcome(tenant_id,candidate.pk,"exception",
                    reason="Quan hệ dự kiến không còn đủ điều kiện.")
        if not changes:
            return results
        actor_id=system_age_actor()
        person=Person.objects.get(tenant_id=tenant_id,pk=person_id)
        effective=cycle.cutoff_date+timedelta(days=1)
        seq,_=next_position(person,effective)
        common={"tenant_id":tenant_id,"person":person,"actor_id":actor_id,
            "valid_from":effective,"from_sequence":seq}
        before,after={},{}
        for candidate,row in changes:
            old,new=row["source_department_id"],row["target_department_id"]
            og,ng=row["source_subgroup_id"],row["target_subgroup_id"]
            if og and (old,og)!=(new,ng):
                group=SubgroupMembership.objects.get(tenant_id=tenant_id,person=person,
                    department_id=old,subgroup_id=og,valid_to__isnull=True)
                close_period(group,effective,seq)
            if candidate.kind=="primary" and old!=new:
                if old:
                    membership=BnMembership.objects.get(tenant_id=tenant_id,person=person,
                        kind="primary",department_id=old,valid_to__isnull=True)
                    close_period(membership,effective,seq)
                if new:
                    BnMembership.objects.create(**common,kind="primary",department_id=new)
            if ng and (old,og)!=(new,ng):
                SubgroupMembership.objects.create(**common,department_id=new,subgroup_id=ng)
            key="ban_con" if candidate.kind=="primary" else "phu_nu"
            before[key]={"department_id":old,"subgroup_id":og}
            after[key]={"department_id":new,"subgroup_id":ng}
        event=PersonVersion.objects.create(tenant_id=tenant_id,person=person,actor_id=actor_id,
            action="age.move",effective_on=effective,sequence=seq,before=before,after=after)
        for candidate,row in changes:
            old,new=row["source_department_id"],row["target_department_id"]
            og,ng=row["source_subgroup_id"],row["target_subgroup_id"]
            if old and old!=new:
                record_unit_warnings(event,lost_bn=old)
            if og and og!=ng:
                for office in UnitOfficeAssignment.objects.filter(tenant_id=tenant_id,person=person,
                        unit_id=old,role__subgroup_id=og,valid_to__isnull=True,valid_from__lte=effective):
                    UnitOfficeWarning.objects.get_or_create(tenant_id=tenant_id,assignment=office,
                        cause_event=event,kind="bn_move")
            results[candidate.kind]=record_outcome(tenant_id,candidate.pk,"success",
                event_id=event.pk,reason=row["warning"])
        AuditEvent.objects.create(tenant_id=tenant_id,actor_id=actor_id,action="age.move",
            object_kind="person",object_id=str(person_id),result="success",
            before=before,after={**after,"cycle_id":cycle.pk,"effective_on":effective.isoformat()})
        return results

def pending_cycle_people(tenant_id, cycle):
    """Caller holds the tenant lock; include cutoff roster and prior projections.

    Use end-of-day effective periods, not today's state: a late intake before
    cutoff must be discovered even when it missed the last preview. Previously
    projected people remain eligible for an explicit exception outcome.
    """
    from django.db.models import Q
    from .models import PersonCapacity, MemberState
    period=Q(valid_to__isnull=True)|Q(valid_to__gt=cycle.cutoff_date)
    capacity=PersonCapacity.objects.filter(tenant_id=tenant_id,kind="official",
        valid_from__lte=cycle.cutoff_date).filter(period).values_list("person_id",flat=True)
    active=MemberState.objects.filter(tenant_id=tenant_id,state="active",
        valid_from__lte=cycle.cutoff_date,person_id__in=capacity).filter(period)
    candidates=AgeCandidate.objects.filter(tenant_id=tenant_id,cycle=cycle)
    people=set(active.values_list("person_id",flat=True))
    people.update(candidates.values_list("person_id",flat=True))
    terminal=set()
    unfinished=set()
    for pid,result in candidates.values_list("person_id","agemove__result"):
        if result in ("success","unchanged","exception"):
            terminal.add(pid)
        else:
            unfinished.add(pid)
    # Retry only people without a complete terminal ledger.
    return sorted(people-(terminal-unfinished))


def persist_person_error(tenant_id, cycle_id, person_id):
    """After a failed worker transaction, record a retryable outcome separately.

    Never copy exception payloads into audit or user-visible ledger; another
    worker may already have completed this person while the lock was released.
    """
    from .context import tenant_transaction
    from .models import Person
    from django.core.exceptions import PermissionDenied
    with tenant_transaction(tenant_id):
        lock_age_configuration(tenant_id)
        if not Tenant.objects.filter(pk=tenant_id,state=Tenant.State.ACTIVE).exists():
            raise PermissionDenied()
        cycle=AgeCycle.objects.filter(tenant_id=tenant_id,pk=cycle_id).first()
        if cycle is not None and cycle.state=="completed":
            return False
        if cycle is None or cycle.state!="running" or timezone.localdate()<=cycle.cutoff_date:
            raise ValidationError("Kỳ không còn trong thời gian xử lý.")
        if not Person.objects.filter(tenant_id=tenant_id,pk=person_id).exists():
            raise ValidationError("Không tìm thấy hồ sơ trong Hội Thánh.")
        candidates=list(AgeCandidate.objects.filter(tenant_id=tenant_id,cycle=cycle,person_id=person_id))
        if not candidates:
            candidates=[AgeCandidate.objects.create(tenant_id=tenant_id,cycle=cycle,person_id=person_id,kind="primary")]
        terminal=AgeMove.objects.filter(tenant_id=tenant_id,candidate__in=candidates).exclude(result="error")
        if terminal.exists():
            return False
        for candidate in candidates:
            record_outcome(tenant_id,candidate.pk,"error",reason="Xử lý chưa thành công; sẽ thử lại.")
        return True


def run_tenant_age_day(tenant_id):
    """One scheduler invocation for one trusted tenant; no HTTP entry point.

    Preview only during the notice window. After cutoff, activate the proven
    rule version and process each pending person in an independent transaction.
    Recheck the complete cutoff roster under the tenant lock before closing.
    """
    from .context import tenant_transaction
    from django.core.exceptions import PermissionDenied
    from django.db import DatabaseError
    with tenant_transaction(tenant_id):
        lock_age_configuration(tenant_id)
        if not Tenant.objects.filter(pk=tenant_id,state=Tenant.State.ACTIVE).exists():
            raise PermissionDenied()
        cycle=AgeCycle.objects.filter(tenant_id=tenant_id,state__in=["scheduled","running"]).first()
        today=timezone.localdate()
        if cycle is None or today<cycle.notice_date:
            return {"status":"idle"}
        if cycle.state=="scheduled" and today<=cycle.cutoff_date:
            return {"status":"preview",**refresh_candidates(tenant_id,cycle.pk)}
        begin_cycle(tenant_id,cycle.pk)
        people=pending_cycle_people(tenant_id,cycle)
        cycle_id=cycle.pk
    processed=errors=0
    for person_id in people:
        try:
            execute_person(tenant_id,cycle_id,person_id)
            processed+=1
        except (ValidationError,DatabaseError):
            # The worker owns its transaction; this is outside its rollback.
            if persist_person_error(tenant_id,cycle_id,person_id):
                errors+=1
    completed=complete_cycle(tenant_id,cycle_id)
    return {"status":"completed" if completed else "running","cycle_id":cycle_id,
        "processed":processed,"errors":errors}


def next_year(day):
    """Same calendar day next year, clamp leap day to the last day of February."""
    try:
        return day.replace(year=day.year+1)
    except ValueError:
        if (day.month,day.day)!=(2,29):
            raise
        return day.replace(year=day.year+1,day=28)


def complete_cycle(tenant_id,cycle_id):
    """Close and (if configured) schedule the next year in one transaction.

    Recompute pending work after acquiring the same tenant lock as the
    membership writers. No catch-up cycles are silently skipped. A repeated
    completion must not create another schedule or audit event.
    """
    from .context import tenant_transaction
    from .models import AuditEvent
    from django.core.exceptions import PermissionDenied
    with tenant_transaction(tenant_id):
        lock_age_configuration(tenant_id)
        if not Tenant.objects.filter(pk=tenant_id,state=Tenant.State.ACTIVE).exists():
            raise PermissionDenied()
        cycle=AgeCycle.objects.select_for_update().filter(tenant_id=tenant_id,pk=cycle_id).first()
        if cycle is not None and cycle.state=="completed":
            return True
        if cycle is None or cycle.state!="running" or timezone.localdate()<=cycle.cutoff_date:
            raise ValidationError("Kỳ chưa sẵn sàng kết thúc.")
        if pending_cycle_people(tenant_id,cycle):
            return False
        if not cycle.rule_version_id or cycle.preview_digest!=version_proof(tenant_id,cycle,cycle.rule_version):
            raise ValidationError("Phiên bản quy tắc của kỳ không còn khớp dự kiến.")
        actor_id=system_age_actor()
        cycle.state="completed"
        cycle.save(update_fields=["state"])
        following=None
        if cycle.recurring:
            following=AgeCycle.objects.create(tenant_id=tenant_id,actor_id=actor_id,
                notice_date=next_year(cycle.notice_date),cutoff_date=next_year(cycle.cutoff_date),
                recurring=True)
        AuditEvent.objects.create(tenant_id=tenant_id,actor_id=actor_id,action="age.complete",
            object_kind="age_cycle",object_id=str(cycle.pk),result="success",
            before={"state":"running"},after={"state":"completed","next_cycle_id":following.pk if following else None})
        if following:
            AuditEvent.objects.create(tenant_id=tenant_id,actor_id=actor_id,action="age.schedule_next",
                object_kind="age_cycle",object_id=str(following.pk),result="success",
                after={"previous_cycle_id":cycle.pk,"notice_date":following.notice_date.isoformat(),
                    "cutoff_date":following.cutoff_date.isoformat(),"recurring":True})
        return True


def run_registered_age_day():
    """Trusted daily dispatcher; use existing registration metadata, never RLS bypass.

    Resolve each tenant separately and skip suspended churches. An ordinary
    domain/DB failure in one tenant must not prevent subsequent tenants running.
    Only aggregate operational counters leave the dispatcher.
    """
    from .context import require_runtime_role,tenant_transaction
    from .models import Registration
    from django.core.exceptions import PermissionDenied
    from django.db import DatabaseError
    require_runtime_role()
    if connection.in_atomic_block or not connection.get_autocommit():
        raise PermissionDenied("Scheduler cần transaction riêng.")
    tenant_ids=list(Registration.objects.filter(state=Registration.State.ACTIVATED)
        .order_by("activated_tenant_id").values_list("activated_tenant_id",flat=True))
    totals={"idle":0,"preview":0,"running":0,"completed":0,"skipped":0,
        "failed":0,"processed":0,"errors":0}
    for tid in tenant_ids:
        try:
            with tenant_transaction(tid):
                active=Tenant.objects.filter(pk=tid,state=Tenant.State.ACTIVE).exists()
            if not active:
                totals["skipped"]+=1
                continue
            result=run_tenant_age_day(tid)
            totals[result["status"]]+=1
            totals["processed"]+=result.get("processed",0)
            totals["errors"]+=result.get("errors",0)
        except (PermissionDenied,ValidationError,DatabaseError):
            totals["failed"]+=1
    return totals
