"""Public registration preparation; credentials are never sent to administrators."""
import uuid

from django.contrib.auth.password_validation import validate_password
from django.db import IntegrityError, transaction
from django.core.exceptions import ValidationError

from tenancy.registration import begin_registration
from .challenges import issue
from .models import AuthChallenge, User
from .security import normalize_email


@transaction.atomic
def register_account(*, name, email, password, church, address, phone=""):
    normalized = normalize_email(email)
    account = User.objects.select_for_update().filter(email_normalized=normalized).first()
    if account is None:
        candidate = User(
            username=uuid.uuid4().hex, email=normalized,
            display_name=name, phone=phone, is_active=False,
        )
        validate_password(password, candidate)
        candidate.set_password(password)
        try:
            with transaction.atomic():
                candidate.save()
            account = candidate
        except IntegrityError:
            account = User.objects.select_for_update().filter(email_normalized=normalized).first()
            if account is None:
                raise
    if (
        account.account_state != User.State.PENDING or account.active_tenant_id
        or account.email_is_verified or not account.check_password(password)
    ):
        return None
    try:
        begin_registration(account.pk, church, address)
    except ValidationError:
        return None
    return issue(account.pk, AuthChallenge.Purpose.VERIFY)
