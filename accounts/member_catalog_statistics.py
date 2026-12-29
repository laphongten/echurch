"""Additional member cards, using the same historical population and permission rules."""
from collections import Counter
from datetime import timedelta
from django.utils import timezone
from django.db.models import Q
from tenancy import statistics as stats, member_catalogs as catalogs
from tenancy.models import MemberState, MemberMovement, PersonVersion
from tenancy.scope_policy import Scope,permission_tuple_exists
from tenancy.people import CIRCUMSTANCES

SUPPORTED={"growth","events","jobs","special","baptism","marital"}

def card(p,key,period):
    scope=Scope("church",p.tenant_id)
    def has(a,f=""): return permission_tuple_exists(p,scope,a,f)
    if key not in SUPPORTED or not has("report.view"):
        return None
    if (period.end<timezone.localdate() or key in ("growth","events")) and not has("audit.view","history"):
        return None
    population,_,_=stats._population(p,period.end,"church")
    states=stats.effective_rows(MemberState,p.tenant_id,period.end)
    from django.db.models import Count
    ambiguous=states.values("person_id").annotate(n=Count("pk")).filter(n__gt=1)
    active=population.filter(pk__in=states.filter(state="active").values("person_id")).exclude(pk__in=ambiguous.values("person_id"))
    config=catalogs.load(p)
    def metrics(counts):
        return [{"label":label,"value":value} for label,value in counts.items()]
    if key=="growth":
        if not has("person.view","state") or period.start.year==1 and period.start.month==1 and period.start.day==1:
            return None
        before=stats._population_summary(p,period.start-timedelta(days=1),branch="church")
        end=stats._population_summary(p,period.end,branch="church")
        # Source summary keys are authoritative; no assumption when missing.
        return metrics({"Đầu kỳ":before["states"]["active"] if before["complete"] else "Không đủ dữ liệu","Cuối kỳ":end["states"]["active"] if end["complete"] else "Không đủ dữ liệu"}),"Số tín hữu đang sinh hoạt đầu kỳ và cuối kỳ."
    if key=="events":
        if not has("person.view","spiritual") or not has("person.view","state"):
            return None
        recorded=MemberMovement.objects.filter(tenant_id=p.tenant_id,status="recorded",occurred_on__range=(period.start,period.end))
        counts={}
        for field,label in (("belief_date","Có ngày tin Chúa trong kỳ"),("baptism_date","Có ngày Báp-têm trong kỳ")):
            values=stats._field_values(p,population,period.end,field)
            counts[label]=sum(day is not None and period.start<=day<=period.end for day in map(stats._date_value,values.values()))
        history=PersonVersion.objects.filter(tenant_id=p.tenant_id,action="person.state",effective_on__range=(period.start,period.end),person_id__in=population.values("pk"))
        from django.db.models import F
        for target,label in (("inactive","Ghi nhận ngưng sinh hoạt"),("deceased","Ghi nhận qua đời")):
            counts[label]=history.filter(after__state=target).exclude(before__state=F("after__state")).count()
        if has("family.view","family") and has("person.view","family"):
            counts["Dâng con đã ghi nhận"]=recorded.filter(event="baby").count()
        return metrics(counts),"Ngày tin Chúa/Báp-têm lấy từ hồ sơ chính thức cuối kỳ, trạng thái từ lịch sử; dâng con từ sự việc đã xác nhận. Không gồm nháp."
    if key=="jobs":
        if not has("person.view","identity"):return None
        values=stats._field_values(p,active,period.end,"occupation")
        lookup=dict(catalogs.choices(config,"occupation"))
        counts=Counter(lookup.get(v,v) if v else "Chưa khai" for v in values.values())
        counts["Thiếu lịch sử"]=active.count()-len(values)
        return metrics(counts),"Tín hữu đang sinh hoạt tại cuối kỳ."
    if not has("person.view","spiritual"):return None
    if key=="special":
        counts={}
        for code,label in CIRCUMSTANCES.items():
            values=stats._field_values(p,active,period.end,code)
            counts[dict(catalogs.choices(config,"special",retain=code)).get(code,label)]=sum(v is True for v in values.values())
        return metrics(counts),"Một tín hữu có thể thuộc nhiều hoàn cảnh; không cộng các nhóm thành tổng dân số."
    if key=="baptism":
        dates=stats._field_values(p,active,period.end,"baptism_date")
        values=stats._field_values(p,active,period.end,"baptism_status")
        counts=Counter()
        for pid in active.values_list("pk",flat=True):
            day=stats._date_value(dates.get(pid))
            if day and day<=period.end or values.get(pid)=="yes": category="yes"
            elif values.get(pid)=="no": category="no"
            else: category="unknown"
            counts[category]+=1
        options=dict(catalogs.DEFINITIONS["structure"][3])
        return metrics({dict(catalogs.choices(config,"structure",retain=k)).get(k,options[k]):counts[k] for k in options}),"Ngày trống không được coi là chưa Báp-têm."
    if key=="marital":
        if not has("person.view","identity"):return None
        values=stats._field_values(p,active,period.end,"marital");births=stats._field_values(p,active,period.end,"birth_date")
        from tenancy.people import age_at
        counts=Counter()
        for pid in active.values_list("pk",flat=True):
            age=age_at(stats._date_value(births.get(pid)),period.end)
            if age is None: counts["Thiếu tuổi"]+=1
            elif age>=18:
                value=values.get(pid)
                if value: counts[dict(catalogs.choices(config,"marital",retain=value)).get(value,value)]+=1
                else: counts["Chưa cập nhật"]+=1
        return metrics(counts),"Tín hữu đang sinh hoạt từ đủ 18 tuổi."
    return None
