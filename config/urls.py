import mimetypes
from pathlib import Path
from django.conf import settings
from django.contrib import admin
from django.db import connection
from django.http import FileResponse, Http404, HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import render
from django.urls import include, path, re_path


def health_check(request):
    """Lightweight readiness probe verifying database connectivity."""
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
        return JsonResponse({'status': 'ok'}, status=200)
    except Exception:
        return JsonResponse({'status': 'error', 'detail': 'database unavailable'}, status=503)


def robots_txt(request):
    """Prevent search engines from indexing studio, admin, auth, and API routes."""
    content = (
        'User-agent: *\n'
        'Disallow: /admin/\n'
        'Disallow: /accounts/\n'
        'Disallow: /portal/\n'
        'Disallow: /api/\n'
        'Allow: /\n'
    )
    return HttpResponse(content, content_type='text/plain; charset=utf-8')


def block_private_media(request, path=''):
    """Blocks direct /media/departments/<slug>/files/* access so permissions are always enforced."""
    return HttpResponseForbidden('Direct access to department file store is disabled. Use the portal file endpoint.')


def serve_public_branding(request, path=''):
    """Safely serves ONLY public org/department branding images (logo & hero) even when DEBUG=False."""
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
    resp['Cache-Control'] = 'public, max-age=86400'
    return resp


def error_403(request, exception=None):
    return render(request, '403.html', {'reason': str(exception) if exception else ''}, status=403)


def error_404(request, exception=None):
    return render(request, '404.html', status=404)


def error_500(request):
    return render(request, '500.html', status=500)


handler403 = 'config.urls.error_403'
handler404 = 'config.urls.error_404'
handler500 = 'config.urls.error_500'

urlpatterns = [
    path('healthz/', health_check, name='healthz'),
    path('robots.txt', robots_txt, name='robots_txt'),
    path('admin/', admin.site.urls),
    path('accounts/', include('apps.accounts.urls')),
    path('api/v1/', include('apps.api.urls')),
    path('', include('apps.audit.urls')),
    path('', include('apps.core.urls')),
    path('', include('apps.filestore.urls')),
    path('', include('apps.departments.urls')),
]

if not getattr(settings, 'ALLOW_DIRECT_MEDIA_SERVING', False):
    urlpatterns += [
        re_path(r'^media/departments/[^/]+/files/(?P<path>.*)$', block_private_media),
    ]

urlpatterns += [
    re_path(r'^media/(?P<path>(?:org/(?:branding|hero)|departments/[^/]+/(?:branding|hero)|users/avatars)/[^/]+)$', serve_public_branding),
]
