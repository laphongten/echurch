"""D-101 rate limits, serialized per key. Internal services only."""
from datetime import timedelta
import hashlib
import hmac
import json

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import RateBucket


def bucket_key(kind, scope, identifier):
    payload = json.dumps([kind, scope, str(identifier)], ensure_ascii=False).encode()
    return hmac.new(settings.SECRET_KEY.encode(), payload, hashlib.sha256).hexdigest()


def attempt(kind, keys, window_seconds, block_seconds, operation, *, count_success=False):
    """keys: (scope, trusted identifier, threshold). Return None on denied/failure.

    Operation is executed under row locks and must return None on ordinary
    credential failure rather than raising; unexpected exceptions roll back.
    Rate counters are committed even for failed credentials.
    """
    with transaction.atomic():
        limits = sorted(
            (bucket_key(kind, scope, value), threshold)
            for scope, value, threshold in keys
        )
        buckets = []
        now = timezone.now()
        cutoff = (now - timedelta(seconds=window_seconds)).timestamp()
        for key, threshold in limits:
            RateBucket.objects.get_or_create(key=key)
            bucket = RateBucket.objects.select_for_update().get(key=key)
            bucket.recent = [stamp for stamp in bucket.recent if stamp > cutoff]
            if bucket.blocked_until and bucket.blocked_until <= now:
                bucket.blocked_until = None
            if bucket.blocked_until or len(bucket.recent) >= threshold:
                return None
            buckets.append((bucket, threshold))
        result = operation()
        if result is None or count_success:
            for bucket, threshold in buckets:
                bucket.recent.append(now.timestamp())
                if len(bucket.recent) >= threshold:
                    bucket.blocked_until = now + timedelta(seconds=block_seconds)
        for bucket, _ in buckets:
            bucket.save(update_fields=["recent", "blocked_until", "updated_at"])
        return result


def request_limit(kind, account_key, source_key, operation):
    if kind not in ("reset", "invite"):
        raise ValueError("Unknown request limit")
    # Count all requests, not only valid accounts; the caller supplies a
    # normalized account identifier and trusted server-side source.
    return attempt(kind, [("account", account_key, 3), ("source", source_key, 20)],
                   3600, 3600, operation, count_success=True)
