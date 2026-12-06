"""Grantable permission catalog derived from ASD-01.3 and FR-USR-04/05/06.

Codes are implementation identifiers, not additional business privileges.
Keep row/field/role/ledger rules in the actual module services. This catalog
limits which tuples may be configured before those modules exist.
"""
from django.core.exceptions import PermissionDenied, ValidationError

# Each row: action, scope kinds, allowed field groups (blank = non-field action).
CATALOG = {
    "org.view": (("church", "unit"), ("",)),
    "org.create": (("church",), ("",)),
    "org.update": (("church", "unit"), ("",)),
    "org.disable": (("church",), ("",)),
    "org.delete": (("church",), ("",)),
    "leadership.assign": (("church", "unit"), ("",)),
    "leadership.end": (("church", "unit"), ("",)),
    "leadership.review": (("church", "unit"), ("",)),
    "person.view": (("church", "unit"), ("identity", "contact", "spiritual", "state", "state_reason", "family")),
    "person.search": (("church", "unit"), ("identity", "contact", "spiritual", "state")),
    "person.edit_contact": (("church", "unit"), ("contact",)),
    "person.create": (("church",), ("",)),
    "person.edit_identity": (("church",), ("identity",)),
    "person.edit_spiritual": (("church",), ("spiritual",)),
    "person.edit_state": (("church",), ("state", "state_reason")),
    "person.external_manage": (("church", "unit"), ("",)),
    "person.change_capacity": (("church",), ("",)),
    "person.merge": (("church",), ("",)),
    "person.delete": (("church",), ("",)),
    "person.import": (("church",), ("",)),
    "family.view": (("church", "unit"), ("family",)),
    "family.manage": (("church",), ("family",)),
    "family.stats": (("church", "unit"), ("family",)),
    "cp.allocate": (("church", "unit"), ("",)),
    "cp.transfer": (("church", "unit"), ("",)),
    "bn.assign_group": (("church", "unit"), ("",)),
    "bn.supplement": (("church", "unit"), ("",)),
    "age.configure": (("church",), ("",)),
    "age.review": (("church", "unit"), ("",)),
    "base.attendance": (("church", "unit"), ("",)),
    # D-078: new church-owned seasonal fund has no fund ID yet.
    "finance.fund_create": (("church",), ("",)),
    "finance.view": (("fund",), ("",)),
    "finance.detail": (("fund",), ("", "donor", "receipt")),
    "finance.create": (("fund",), ("", "donor", "receipt")),
    "finance.edit": (("fund",), ("", "donor", "receipt")),
    "finance.cancel": (("fund",), ("",)),
    "finance.category": (("fund",), ("",)),
    "finance.opening_adjust": (("fund",), ("",)),
    "finance.lock": (("fund",), ("",)),
    "finance.reopen": (("fund",), ("",)),
    "finance.transfer": (("fund",), ("",)),
    "finance.settle": (("fund",), ("",)),
    "finance.monitor": (("fund",), ("",)),
    "report.view": (("church", "unit", "fund"), ("",)),
    "report.detail": (("church", "unit", "fund"), ("", "identity", "contact", "spiritual", "state", "family", "donor", "receipt")),
    "report.export": (("church", "unit", "fund"), ("", "identity", "contact", "spiritual", "state", "family", "donor", "receipt")),
    "file.download": (("church", "unit", "fund"), ("", "receipt", "donor")),
    "audit.view": (("church", "unit", "fund"), ("access", "history", "donor", "receipt")),
}


def validated_tuples(scope_kind, pairs):
    if scope_kind not in ("church", "unit", "fund") or not pairs:
        raise ValidationError("Chọn phạm vi và quyền thao tác.")
    result = set()
    for action, field in pairs:
        spec = CATALOG.get(action)
        if not spec or scope_kind not in spec[0] or field not in spec[1]:
            raise PermissionDenied("Quyền không thuộc ma trận được phép cấp.")
        result.add((action, field))
    return result
