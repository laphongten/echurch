"""Internal maintenance entry point; default is read-only inventory."""
import json

from django.core.management.base import BaseCommand, CommandError
from django.core.exceptions import PermissionDenied
from django.utils import timezone

from tenancy.maintenance import retention_inventory, record_all_expired_grants, redact_terminal_tokens


class Command(BaseCommand):
    help = "Review D-104 retention and optionally record expiry or redact terminal tokens."

    def add_arguments(self, parser):
        parser.add_argument("--record-expiry", action="store_true")
        parser.add_argument("--redact-terminal-tokens", action="store_true")

    def handle(self, *args, **options):
        now = timezone.now()
        try:
            result = {"inventory": retention_inventory(now=now)}
            if options["redact_terminal_tokens"]:
                result["redacted"] = redact_terminal_tokens(now=now)
            if options["record_expiry"]:
                result["expiry_events"] = record_all_expired_grants(now=now)
        except PermissionDenied as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(json.dumps(result, sort_keys=True))
