from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models, transaction

from .security import normalize_email


class User(AbstractUser):
    class State(models.TextChoices):
        PENDING = "pending", "Chờ kích hoạt"
        ACTIVE = "active", "Đang hoạt động"
        DISABLED = "disabled", "Đã vô hiệu hóa"

    display_name = models.TextField(blank=True)
    phone = models.TextField(blank=True)
    email_normalized = models.CharField(max_length=254, null=True, blank=True, unique=True, editable=False)
    verified_email = models.CharField(max_length=254, blank=True, editable=False)
    verified_at = models.DateTimeField(null=True, blank=True, editable=False)
    account_state = models.CharField(max_length=8, choices=State.choices, default=State.PENDING)
    session_epoch = models.PositiveBigIntegerField(default=0, editable=False)
    active_tenant = models.ForeignKey('tenancy.Tenant', null=True, blank=True, editable=False, on_delete=models.PROTECT)

    class Meta(AbstractUser.Meta):
        constraints = [
            models.CheckConstraint(condition=models.Q(account_state__in=["pending", "active", "disabled"]), name="account_state_valid"),
        ]

    @property
    def email_is_verified(self):
        try:
            return bool(self.verified_at and self.email_normalized
                and self.verified_email == self.email_normalized
                and normalize_email(self.email) == self.email_normalized)
        except ValidationError:
            return False

    @property
    def can_use_account(self):
        return self.is_active and self.account_state == self.State.ACTIVE and self.email_is_verified

    def save(self, *args, **kwargs):
        fields = kwargs.get("update_fields")
        if fields is None or "email" in fields:
            self.email_normalized = normalize_email(self.email) if self.email.strip() else None
            if fields is not None:
                kwargs["update_fields"] = set(fields) | {"email_normalized"}
            if self.pk and not self._state.adding:
                with transaction.atomic():
                    old = type(self).objects.select_for_update().get(pk=self.pk)
                    if old.email_normalized != self.email_normalized:
                        self.verified_email = ""
                        self.verified_at = None
                        self.session_epoch = old.session_epoch + 1
                        if fields is not None:
                            kwargs["update_fields"] |= {"verified_email", "verified_at", "session_epoch"}
                    elif fields is None:
                        # Ordinary full profile saves must not overwrite a newer security epoch.
                        self.verified_email = old.verified_email
                        self.verified_at = old.verified_at
                        self.session_epoch = old.session_epoch
                    return super().save(*args, **kwargs)
        super().save(*args, **kwargs)


class AuthChallenge(models.Model):
    class Purpose(models.TextChoices):
        VERIFY = "verify", "Xác minh email"
        RESET = "reset", "Đặt lại mật khẩu"

    account = models.ForeignKey(User, on_delete=models.PROTECT)
    purpose = models.CharField(max_length=8, choices=Purpose.choices)
    digest = models.CharField(max_length=64, unique=True, editable=False, null=True, blank=True)
    email_snapshot = models.CharField(max_length=254, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(purpose__in=["verify", "reset"]), name="auth_challenge_purpose_valid"),
        ]
        indexes = [
            models.Index(fields=["account", "purpose"], name="auth_challenge_account_kind"),
        ]

class RateBucket(models.Model):
    """Bounded recent attempt timestamps; keys are keyed digests, not email/IP."""
    key = models.CharField(max_length=64, unique=True)
    recent = models.JSONField(default=list)
    blocked_until = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)


class AuthSession(models.Model):
    account = models.ForeignKey(User, on_delete=models.PROTECT)
    digest = models.CharField(max_length=64, unique=True, editable=False)
    epoch = models.PositiveBigIntegerField()
    created_at = models.DateTimeField()
    last_seen = models.DateTimeField()
    second_factor_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)


class TotpDevice(models.Model):
    account = models.OneToOneField(User, on_delete=models.PROTECT)
    encrypted_secret = models.TextField(editable=False)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    last_used_step = models.BigIntegerField(null=True, blank=True)


class RecoveryCode(models.Model):
    device = models.ForeignKey(TotpDevice, on_delete=models.PROTECT)
    digest = models.CharField(max_length=64, unique=True, editable=False)
    used_at = models.DateTimeField(null=True, blank=True)

class PlatformGrant(models.Model):
    """Global platform action; never a grant to church data."""
    account = models.ForeignKey(User, on_delete=models.PROTECT)
    action_code = models.CharField(max_length=100)
    starts_at = models.DateTimeField()
    expires_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(expires_at__isnull=True) | models.Q(expires_at__gt=models.F("starts_at")), name="platform_grant_valid_interval"),
        ]


class SecurityEvent(models.Model):
    account = models.ForeignKey(User, on_delete=models.PROTECT, null=True, blank=True)
    action = models.CharField(max_length=100)
    result = models.CharField(max_length=16)
    created_at = models.DateTimeField(auto_now_add=True)
