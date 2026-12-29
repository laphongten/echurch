"""Directory criteria mapped to real permitted fields. Never infer a missing date as no baptism."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.utils import timezone
from . import member_catalogs as catalogs
from .models import (FamilyMember,FamilyRepresentative,NewBelieverPeriod,BnMembership,
                     CpMembership,MinistryAssignment,DeaconMembership,BtsAssignment,UnitOfficeAssignment)

FILTERS=("marital","structure","faith","family","occupation","relation","contact","roles","missing","quick")

def criteria(p,config,church_list,export=False):
    from .people import allowed
    def grants(field):
        return church_list and allowed(p,"person.view",field) and allowed(p,"person.search",field) and (not export or allowed(p,"report.export",field))
    identity=grants("identity")
    spiritual=grants("spiritual")
    contact=grants("contact")
    family=church_list and allowed(p,"family.view","family") and allowed(p,"person.view","family") and identity and (not export or allowed(p,"report.export","family"))
    org=identity and allowed(p,"org.view")
    choices={}
    for key, ok in (("marital",spiritual),("structure",spiritual),("faith",spiritual),("family",spiritual),
                    ("occupation",identity),("relation",family),("contact",contact and family),("roles",org)):
        if ok:
            values=catalogs.choices(config,key)
            if key=="faith":
                values=[(v,l) for v,l in values if v!="visitor"]
            choices[key]=values
    missing={"birth_date":identity,"gender":identity,"marital":spiritual,"belief_date":spiritual,
        "baptism":spiritual,"phone":contact,"email":contact,"address":contact,"cp":org}
    quick={"birthday":identity,"senior":identity,"new":spiritual,"baptism":spiritual,"department":org,"phone":contact}
    choices["missing"]=[(v,l) for v,l in catalogs.choices(config,"missing") if missing.get(v)]
    choices["quick"]=[(v,l) for v,l in catalogs.choices(config,"quick") if quick.get(v)]
    return choices

def apply(p,rows,config,selections,church_list,export=False):
    from .people import birth_cutoff,filter_values
    options=criteria(p,config,church_list,export)
    today=timezone.localdate()
    believers=NewBelieverPeriod.objects.filter(tenant_id=p.tenant_id,valid_to__isnull=True).values("person_id")
    links=FamilyMember.objects.filter(tenant_id=p.tenant_id,valid_to__isnull=True,family__closed_on__isnull=True)
    reps=FamilyRepresentative.objects.filter(tenant_id=p.tenant_id,valid_to__isnull=True,member__valid_to__isnull=True,member__person__phone__gt="").values("family_id")
    yes=Q(baptism_status="yes")|Q(baptism_date__isnull=False)
    no=Q(baptism_status="no",baptism_date__isnull=True)
    baptism_unknown=Q(baptism_status__in=("","unknown"),baptism_date__isnull=True)
    missing_phone=Q(phone="") & ~Q(pk__in=links.filter(family_id__in=reps).values("person_id"))
    missing_map={"birth_date":Q(birth_date__isnull=True),"gender":Q(gender=""),"marital":Q(marital=""),"belief_date":Q(belief_date__isnull=True),
        "baptism":baptism_unknown,"phone":missing_phone,"email":Q(email=""),"address":Q(address=""),
        "cp":~Q(pk__in=CpMembership.objects.filter(tenant_id=p.tenant_id,valid_to__isnull=True).values("person_id"))}
    quick_map={"birthday":Q(birth_date__month=today.month),"senior":Q(birth_date__lte=birth_cutoff(today,60)),
        "new":Q(pk__in=believers),"baptism":no,
        "department":~Q(pk__in=BnMembership.objects.filter(tenant_id=p.tenant_id,valid_to__isnull=True,kind="primary").values("person_id")),
        "phone":missing_phone}
    for key,raw in selections.items():
        values=filter_values(raw)
        if not values: continue
        if key not in options or any(v not in dict(options[key]) for v in values):
            raise PermissionDenied()
        predicate=Q(pk__in=[])
        for value in values:
            if key=="marital": term=Q(marital=value)
            elif key=="occupation": term=Q(occupation=value)
            elif key=="family": term=Q(family_condition=value)
            elif key=="structure": term={"yes":yes,"no":no,"unknown":baptism_unknown}[value]
            elif key=="faith": term=Q(pk__in=believers) if value=="new" else ~Q(pk__in=believers)
            elif key=="relation": term=Q(pk__in=links.filter(relationship=value).values("person_id"))
            elif key=="contact": term=~Q(phone="") if value=="personal" else Q(phone="") & ~missing_phone
            elif key=="roles":
                if value in ("pastor","assistant","staff"):
                    queryset=MinistryAssignment.objects.filter(tenant_id=p.tenant_id,valid_to__isnull=True,kind=value)
                elif value=="deacon":
                    queryset=DeaconMembership.objects.filter(tenant_id=p.tenant_id,valid_to__isnull=True)
                elif value in ("bts","secretary","treasurer","additional"):
                    queryset=BtsAssignment.objects.filter(tenant_id=p.tenant_id,valid_to__isnull=True,deacon__valid_to__isnull=True)
                    if value!="bts": queryset=queryset.filter(kind=value)
                    predicate|=Q(pk__in=queryset.values("deacon__person_id"))
                    continue
                else:
                    queryset=UnitOfficeAssignment.objects.filter(tenant_id=p.tenant_id,valid_to__isnull=True)
                    if value=="head": queryset=queryset.filter(kind="head")
                    elif value=="unit_treasurer": queryset=queryset.filter(kind="treasurer")
                term=Q(pk__in=queryset.values("person_id"))
            elif key=="missing": term=missing_map[value]
            elif key=="quick": term=quick_map[value]
            else: raise ValidationError("Bộ lọc chưa hỗ trợ.")
            predicate|=term
        rows=rows.filter(predicate)
    return rows,options
