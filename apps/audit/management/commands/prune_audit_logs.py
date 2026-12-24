from datetime import timedelta
from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.audit.models import AuditLog


class Command(BaseCommand):
    help = 'Deletes AuditLog entries older than AUDIT_LOG_MAX_DAYS (or --days override).'

    def add_arguments(self, parser):
        parser.add_argument('--days', type=int, default=None, help='Override AUDIT_LOG_MAX_DAYS from .env')

    def handle(self, *args, **options):
        days = options['days'] if options['days'] is not None else getattr(settings, 'AUDIT_LOG_MAX_DAYS', 365)
        if days <= 0:
            self.stdout.write(self.style.WARNING('Retention disabled (days <= 0). Nothing pruned.'))
            return
        cutoff = timezone.now() - timedelta(days=days)
        deleted, _ = AuditLog.objects.filter(timestamp__lt=cutoff).delete()
        self.stdout.write(self.style.SUCCESS(f'Pruned {deleted} audit log entries older than {days} days.'))
