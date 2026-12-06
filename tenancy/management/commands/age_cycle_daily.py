"""Internal scheduler entry point. No HTTP route or client tenant input."""
import json

from django.core.exceptions import PermissionDenied
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from tenancy.age_cycles import run_registered_age_day


class Command(BaseCommand):
    help = "Run the daily age-cycle job for registered active churches under the runtime database role."

    def add_arguments(self, parser):
        parser.add_argument("--execute", action="store_true",
            help="Explicitly enable the daily job; without this flag no work is performed.")

    def handle(self, *args, **options):
        if not options["execute"]:
            raise CommandError("Cần --execute để thực thi Tiễn–Đón.")
        try:
            result=run_registered_age_day()
        except (PermissionDenied,DatabaseError):
            raise CommandError("Không thể khởi tạo tác vụ Tiễn–Đón an toàn.") from None
        self.stdout.write(json.dumps(result,sort_keys=True))
        if result["failed"] or result["errors"]:
            raise CommandError("Có kỳ hoặc trường hợp chưa hoàn tất; cần kiểm tra và chạy lại.")
