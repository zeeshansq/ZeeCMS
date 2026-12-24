import csv
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import render
from apps.accounts.permissions import require_department_access, require_org_admin
from apps.departments.models import Department
from .models import AuditLog


def _export_csv(qs, filename: str) -> HttpResponse:
    resp = HttpResponse(content_type='text/csv; charset=utf-8')
    resp['Content-Disposition'] = f'attachment; filename="{filename}"'
    writer = csv.writer(resp)
    writer.writerow(['Timestamp', 'User', 'Directorate', 'Action', 'Target Type', 'Target Label', 'Details', 'IP', 'Status'])
    for log in qs[:5000]:
        writer.writerow([
            log.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
            log.actor_username or 'anonymous',
            log.department.code if log.department_id and log.department else 'ORG',
            log.action,
            log.target_type,
            log.target_label,
            log.details,
            log.ip_address or '',
            log.status,
        ])
    return resp


@require_org_admin
def org_audit_log(request):
    qs = AuditLog.objects.select_related('actor', 'department')
    action_q = request.GET.get('action', '').strip()
    status_q = request.GET.get('status', '').strip()
    dept_q = request.GET.get('dept', '').strip()
    text_q = request.GET.get('q', '').strip()

    if action_q:
        qs = qs.filter(action__icontains=action_q)
    if status_q:
        qs = qs.filter(status=status_q)
    if dept_q == 'org':
        qs = qs.filter(department__isnull=True)
    elif dept_q:
        qs = qs.filter(department__slug=dept_q)
    if text_q:
        qs = qs.filter(
            Q(actor_username__icontains=text_q)
            | Q(target_label__icontains=text_q)
            | Q(details__icontains=text_q)
            | Q(action__icontains=text_q)
        )

    if request.GET.get('export') == 'csv':
        return _export_csv(qs, 'pnra-org-audit-logs.csv')

    page_obj = Paginator(qs, 40).get_page(request.GET.get('page'))
    return render(request, 'studio/org_audit.html', {
        'logs': page_obj,
        'page_obj': page_obj,
        'departments': Department.objects.all().order_by('order', 'name'),
        'action_q': action_q,
        'status_q': status_q,
        'dept_q': dept_q,
        'text_q': text_q,
    })


@require_department_access
def dept_audit_log(request, dept_slug):
    department = request.department
    qs = AuditLog.objects.filter(department=department).select_related('actor')
    status_q = request.GET.get('status', '').strip()
    text_q = request.GET.get('q', '').strip()
    if status_q:
        qs = qs.filter(status=status_q)
    if text_q:
        qs = qs.filter(
            Q(actor_username__icontains=text_q)
            | Q(target_label__icontains=text_q)
            | Q(details__icontains=text_q)
            | Q(action__icontains=text_q)
        )

    if request.GET.get('export') == 'csv':
        return _export_csv(qs, f'pnra-{department.slug}-audit-logs.csv')

    page_obj = Paginator(qs, 30).get_page(request.GET.get('page'))
    return render(request, 'studio/dept_audit.html', {
        'department': department,
        'logs': page_obj,
        'page_obj': page_obj,
        'status_q': status_q,
        'text_q': text_q,
        'studio_tab': 'audit',
    })
