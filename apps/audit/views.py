from django.db.models import Q
from django.shortcuts import render
from apps.accounts.permissions import require_department_access, require_org_admin
from apps.departments.models import Department
from .models import AuditLog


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

    logs = qs[:250]
    departments = Department.objects.all().order_by('order', 'name')
    return render(request, 'studio/org_audit.html', {
        'logs': logs,
        'departments': departments,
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
    return render(request, 'studio/dept_audit.html', {
        'department': department,
        'logs': qs[:200],
        'status_q': status_q,
        'text_q': text_q,
        'studio_tab': 'audit',
    })
