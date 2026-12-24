import mimetypes
import os
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db.models import F
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from apps.accounts.permissions import user_can_manage_department
from apps.audit.utils import log_audit
from apps.departments.models import Department
from .models import StoredFile


def serve_file(request, dept_slug, file_id):
    """
    Serves a file strictly scoped to its department.
    Private files are ONLY accessible to that department's editors/admins or Org Admins.
    Non-inline-safe extensions (HTML, SVG, ZIP, Office docs, etc.) are forced as downloads.
    """
    department = get_object_or_404(Department, slug=dept_slug)
    stored = get_object_or_404(StoredFile, pk=file_id, department=department)

    if not stored.is_public and not user_can_manage_department(request.user, department):
        log_audit(request, 'file.access_denied', 'StoredFile', stored.title,
                  'Blocked access to private department file', department=department, status='denied')
        raise PermissionDenied('This file is private to its department.')

    if not stored.file or not os.path.exists(stored.file.path):
        raise Http404('File not found on disk.')

    safe_name = os.path.basename(stored.original_name or os.path.basename(stored.file.name)) or 'download'
    ext = os.path.splitext(safe_name)[1].lower()
    inline_safe = getattr(settings, 'INLINE_SAFE_EXTENSIONS', {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.pdf', '.txt'})
    force_download = (request.GET.get('download') == '1') or (ext not in inline_safe)

    # Count only intentional downloads (not inline <img> page views)
    if force_download:
        StoredFile.objects.filter(pk=stored.pk).update(download_count=F('download_count') + 1)
        if getattr(settings, 'AUDIT_LOG_DOWNLOADS', False):
            log_audit(request, 'file.download', 'StoredFile', stored.title, safe_name, department=department)

    content_type, _ = mimetypes.guess_type(stored.file.path)
    if not force_download and ext in {'.html', '.htm', '.svg', '.xml'}:
        force_download = True
        content_type = 'application/octet-stream'

    response = FileResponse(
        open(stored.file.path, 'rb'),
        content_type=content_type or 'application/octet-stream',
        as_attachment=force_download,
        filename=safe_name,
    )
    response['X-Content-Type-Options'] = 'nosniff'
    return response
