from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver
from .utils import log_audit


@receiver(user_logged_in)
def _on_login(sender, request, user, **kwargs):
    dept = getattr(getattr(user, 'profile', None), 'department', None)
    log_audit(request, 'auth.login', 'User', user.username, 'Signed in successfully', department=dept)


@receiver(user_logged_out)
def _on_logout(sender, request, user, **kwargs):
    if user:
        dept = getattr(getattr(user, 'profile', None), 'department', None)
        log_audit(request, 'auth.logout', 'User', user.username, 'Signed out', department=dept, actor=user)


@receiver(user_login_failed)
def _on_login_failed(sender, credentials, request, **kwargs):
    username = (credentials or {}).get('username', 'unknown')
    log_audit(request, 'auth.login_failed', 'User', str(username)[:150], 'Invalid credentials', status='denied')
