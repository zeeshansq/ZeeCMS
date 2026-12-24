import mimetypes
import os
from pathlib import Path
from django.conf import settings
from django.contrib import admin
from django.http import FileResponse, Http404, HttpResponseForbidden
from django.urls import include, path, re_path


def block_private_media(request, path=''):
    """Blocks direct /media/departments/<slug>/files/* access so permissions are always enforced."""
    return HttpResponseForbidden('Direct access to department file store is disabled. Use the portal file endpoint.')


def serve_public_branding(request, path=''):
    """
    Safely serves ONLY public org/department branding images (logo & hero) even when DEBUG=False.
    Department file store uploads under departments/*/files/* are never reachable here.
    """
    media_root = Path(settings.MEDIA_ROOT).resolve()
    target = (media_root / path).resolve()
    try:
        target.relative_to(media_root)
    except ValueError:
        raise Http404('Invalid path')
    if not target.is_file():
        raise Http404('Asset not found')
    content_type, _ = mimetypes.guess_type(str(target))
    resp = FileResponse(open(target, 'rb'), content_type=content_type or 'application/octet-stream')
    resp['X-Content-Type-Options'] = 'nosniff'
    return resp


urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('apps.accounts.urls')),
    path('', include('apps.audit.urls')),
    path('', include('apps.core.urls')),
    path('', include('apps.filestore.urls')),
    path('', include('apps.departments.urls')),
]

# Always block direct access to department file store uploads unless explicitly overridden
if not getattr(settings, 'ALLOW_DIRECT_MEDIA_SERVING', False):
    urlpatterns += [
        re_path(r'^media/departments/[^/]+/files/(?P<path>.*)$', block_private_media),
    ]

# Serve ONLY public branding/hero images cleanly in both dev and DEBUG=False production
urlpatterns += [
    re_path(r'^media/(?P<path>(?:org/(?:branding|hero)|departments/[^/]+/(?:branding|hero))/[^/]+)$', serve_public_branding),
]
