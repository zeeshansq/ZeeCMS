from functools import wraps
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404
from apps.departments.models import Department


def get_user_profile(user):
    """Read-only safe profile lookup without creating invalid department-less editor records."""
    if not user.is_authenticated:
        return None
    from apps.accounts.models import UserProfile
    profile = UserProfile.objects.filter(user=user).select_related('department').first()
    if profile is None and user.is_superuser:
        profile, _ = UserProfile.objects.get_or_create(
            user=user,
            defaults={'role': UserProfile.ROLE_ORG_ADMIN},
        )
    return profile


def is_org_admin(user):
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    profile = get_user_profile(user)
    return bool(profile and profile.role == 'org_admin')


def user_can_manage_department(user, department):
    if not user.is_authenticated:
        return False
    if is_org_admin(user):
        return True
    profile = get_user_profile(user)
    return bool(profile and profile.department_id == department.id)


def require_org_admin(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not is_org_admin(request.user):
            from apps.audit.utils import log_audit
            log_audit(request, 'access.denied', 'OrgAdminArea', request.path,
                      'Non-admin attempted org admin access', status='denied')
            raise PermissionDenied('Only Organization Admins can access this area.')
        return view_func(request, *args, **kwargs)
    return _wrapped


def require_department_access(view_func):
    """
    Strictly scopes the view to the requested department slug.
    Department users can NEVER access, edit, upload, or delete items in another department.
    """
    @login_required
    @wraps(view_func)
    def _wrapped(request, dept_slug, *args, **kwargs):
        department = get_object_or_404(Department, slug=dept_slug)
        if not user_can_manage_department(request.user, department):
            from apps.audit.utils import log_audit
            log_audit(request, 'access.denied', 'Department', department.code,
                      f'Blocked cross-department access to {request.path}', department=department, status='denied')
            raise PermissionDenied(
                f'Access denied: you do not have permission to manage the "{department.name}" portal.'
            )
        request.department = department
        return view_func(request, dept_slug=dept_slug, *args, **kwargs)
    return _wrapped


def require_department_admin(view_func):
    """Allows Org Admins and Department Portal Admins (not plain editors) to change portal settings."""
    @login_required
    @wraps(view_func)
    def _wrapped(request, dept_slug, *args, **kwargs):
        department = get_object_or_404(Department, slug=dept_slug)
        if is_org_admin(request.user):
            request.department = department
            return view_func(request, dept_slug=dept_slug, *args, **kwargs)
        profile = get_user_profile(request.user)
        if profile and profile.department_id == department.id and profile.role == 'dept_admin':
            request.department = department
            return view_func(request, dept_slug=dept_slug, *args, **kwargs)
        from apps.audit.utils import log_audit
        log_audit(request, 'access.denied', 'DepartmentSettings', department.code,
                  'Non-admin attempted to change portal settings', department=department, status='denied')
        raise PermissionDenied(
            f'Access denied: only Portal Admins for "{department.name}" or Organization Admins can change settings.'
        )
    return _wrapped
