"""Versioned REST-style JSON API (v1) reusing service-layer logic and permissions."""

from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from apps.accounts.permissions import user_can_manage_department
from apps.audit.models import AuditLog
from apps.departments.models import Department
from apps.departments.services import get_active_news, store_department_file
from apps.filestore.models import StoredFile
from apps.pages.models import Page
from .responses import api_error, api_ok


@require_GET
def health(request):
    return api_ok({
        'status': 'healthy',
        'service': 'ZeeCMS API',
        'version': 'v1',
        'timestamp': timezone.now().isoformat(),
    })


@require_GET
def department_list(request):
    depts = Department.objects.filter(is_active=True).order_by('order', 'name')
    data = [
        {
            'slug': d.slug,
            'code': d.code,
            'name': d.name,
            'description': d.short_description,
            'primary_color': d.primary_color,
            'portal_url': d.get_absolute_url(),
            'is_maintenance': d.is_maintenance,
        }
        for d in depts
    ]
    return api_ok(data, meta={'count': len(data)})


@require_GET
def department_detail(request, dept_slug):
    dept = get_object_or_404(Department, slug=dept_slug)
    can_manage = user_can_manage_department(request.user, dept)
    if (not dept.is_active or dept.is_maintenance) and not can_manage:
        return api_error('Department portal is currently unavailable.', code='maintenance', status=503)
    pages_qs = Page.objects.filter(department=dept)
    if not can_manage:
        pages_qs = pages_qs.filter(status='published')
    return api_ok({
        'slug': dept.slug,
        'code': dept.code,
        'name': dept.name,
        'description': dept.short_description,
        'primary_color': dept.primary_color,
        'secondary_color': dept.secondary_color,
        'accent_color': dept.accent_color,
        'portal_url': dept.get_absolute_url(),
        'pages_count': pages_qs.count(),
        'active_news_count': get_active_news(dept).count(),
    })


@require_GET
def department_pages(request, dept_slug):
    dept = get_object_or_404(Department, slug=dept_slug)
    can_manage = user_can_manage_department(request.user, dept)
    qs = Page.objects.filter(department=dept)
    if not can_manage:
        qs = qs.filter(status='published')
    data = [
        {
            'id': p.id,
            'title': p.title,
            'slug': p.slug,
            'summary': p.summary,
            'status': p.status,
            'is_homepage': p.is_homepage,
            'url': p.get_absolute_url(),
            'updated_at': p.updated_at.isoformat(),
        }
        for p in qs.order_by('-is_homepage', 'title')
    ]
    return api_ok(data, meta={'count': len(data), 'department': dept.code})


@require_GET
def department_news(request, dept_slug):
    dept = get_object_or_404(Department, slug=dept_slug)
    category = request.GET.get('category', '').strip()
    try:
        limit = max(1, min(100, int(request.GET.get('limit', 25))))
    except ValueError:
        limit = 25
    items = get_active_news(dept, limit=limit, category=category)
    data = [
        {
            'id': n.id,
            'title': n.title,
            'summary': n.summary,
            'category': n.category,
            'is_pinned': n.is_pinned,
            'publish_date': n.publish_date.isoformat(),
            'expiry_date': n.expiry_date.isoformat() if n.expiry_date else None,
            'url': n.get_url(),
        }
        for n in items
    ]
    return api_ok(data, meta={'count': len(data), 'department': dept.code})


@require_GET
def department_files(request, dept_slug):
    dept = get_object_or_404(Department, slug=dept_slug)
    can_manage = user_can_manage_department(request.user, dept)
    qs = StoredFile.objects.filter(department=dept).select_related('folder', 'category')
    if not can_manage:
        qs = qs.filter(is_public=True)
    file_type = request.GET.get('type', '').strip()
    if file_type:
        qs = qs.filter(file_type=file_type)
    data = [
        {
            'id': f.id,
            'title': f.title,
            'original_name': f.original_name,
            'type': f.file_type,
            'size_bytes': f.file_size,
            'size_display': f.size_display,
            'folder': f.folder.name if f.folder else 'Root',
            'category': f.category.name if f.category else None,
            'is_public': f.is_public,
            'url': f.get_public_url(),
        }
        for f in qs[:200]
    ]
    return api_ok(data, meta={'count': len(data), 'department': dept.code})


@require_POST
def department_file_upload(request, dept_slug):
    dept = get_object_or_404(Department, slug=dept_slug)
    if not request.user.is_authenticated:
        return api_error('Authentication required.', code='unauthorized', status=401)
    if not user_can_manage_department(request.user, dept):
        return api_error('You do not have permission to upload to this department.', code='forbidden', status=403)
    uploaded = request.FILES.get('file')
    if not uploaded:
        return api_error('No file field provided.', code='missing_file', status=400)
    is_public = request.POST.get('is_public', '1') in ('1', 'true', 'on', 'True')
    try:
        sf = store_department_file(
            dept,
            uploaded,
            title=request.POST.get('title', ''),
            description=request.POST.get('description', ''),
            is_public=is_public,
            user=request.user,
            request=request,
            source='api-v1',
        )
    except ValidationError as exc:
        return api_error(str(exc.message), code='invalid_file', status=400)

    return api_ok({
        'id': sf.id,
        'title': sf.title,
        'type': sf.file_type,
        'size_display': sf.size_display,
        'is_public': sf.is_public,
        'url': sf.get_public_url(),
    }, status=201)


@require_GET
def department_audit(request, dept_slug):
    dept = get_object_or_404(Department, slug=dept_slug)
    if not request.user.is_authenticated:
        return api_error('Authentication required.', code='unauthorized', status=401)
    if not user_can_manage_department(request.user, dept):
        return api_error('Access denied for this department audit log.', code='forbidden', status=403)
    logs = AuditLog.objects.filter(department=dept)[:100]
    data = [
        {
            'id': log.id,
            'timestamp': log.timestamp.isoformat(),
            'actor': log.actor_username,
            'action': log.action,
            'target_type': log.target_type,
            'target_label': log.target_label,
            'details': log.details,
            'status': log.status,
        }
        for log in logs
    ]
    return api_ok(data, meta={'count': len(data), 'department': dept.code})
