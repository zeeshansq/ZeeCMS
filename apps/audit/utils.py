from django.conf import settings
from .models import AuditLog


def get_client_ip(request):
    if not request:
        return None
    if getattr(settings, 'TRUST_X_FORWARDED_FOR', False):
        xff = request.META.get('HTTP_X_FORWARDED_FOR')
        if xff:
            return xff.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


def log_audit(request, action: str, target_type: str = '', target_label: str = '',
              details: str = '', department=None, status: str = 'success', actor=None):
    """Lightweight, fail-safe audit logger controlled by AUDIT_LOG_ENABLED in .env."""
    if not getattr(settings, 'AUDIT_LOG_ENABLED', True):
        return None
    try:
        user = actor
        if user is None and request is not None and getattr(request, 'user', None) and request.user.is_authenticated:
            user = request.user
        username = user.username if user else ''
        return AuditLog.objects.create(
            actor=user,
            actor_username=username,
            department=department,
            action=action[:60],
            target_type=target_type[:60],
            target_label=(target_label or '')[:200],
            details=(details or '')[:1000],
            ip_address=get_client_ip(request),
            status=status,
        )
    except Exception:
        return None
