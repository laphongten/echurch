"""Public registration preparation; credentials are never sent to administrators."""
import uuid
from datetime import timedelta

from django.contrib.auth.password_validation import validate_password
from django.db import IntegrityError, transaction
from django.core.exceptions import ValidationError
from django.utils import timezone

from tenancy.registration import begin_registration
from .challenges import issue
from .models import AuthChallenge, SecurityEvent, User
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
    # D-100: repeated issuance on the same password-validated pending
    # account is an anomaly signal, not evidence of a duplicate church.
    # Use the existing one-hour / three-request D-101 request scale as
    # a review signal only. Do not change the verification lifetime,
    # block legitimate first-time registrations or trust client flags.
    recent = AuthChallenge.objects.filter(account=account,
        purpose=AuthChallenge.Purpose.VERIFY,
        created_at__gt=timezone.now() - timedelta(hours=1))
    suspicious = recent.count() >= 3
    try:
        begin_registration(account.pk, church, address, security_flag=suspicious)
    except ValidationError:
        return None
    if suspicious and not SecurityEvent.objects.filter(account=account,
            action="registration.anomaly", result="review").exists():
        SecurityEvent.objects.create(account=account, action="registration.anomaly", result="review")
    return issue(account.pk, AuthChallenge.Purpose.VERIFY)
