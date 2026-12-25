from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
import json
from apps.accounts.permissions import require_org_admin, is_org_admin, get_user_profile
from apps.audit.utils import log_audit
from apps.core.security import (
    make_unique_slug,
    sanitize_css,
    validate_choice,
    validate_hex_color,
    validate_image_upload,
    validate_safe_url,
    validate_uploaded_file,
)
from apps.departments.models import Department
from apps.news.models import NewsItem
from apps.pages.models import Page
from apps.pages.sanitizer import sanitize_html
from apps.filestore.models import StoredFile
from .models import OrgSettings, CommonTopNavItem


def home(request):
    org_settings = OrgSettings.get_solo()
    departments = Department.objects.filter(is_active=True).order_by('order', 'name')
    today = timezone.now().date()
    latest_news = (
        NewsItem.objects.filter(is_active=True, department__is_active=True)
        .filter(Q(expiry_date__isnull=True) | Q(expiry_date__gte=today))
        .select_related('department')[: org_settings.org_news_max_items]
    )
    stats = {
        'departments': departments.count(),
        'pages': Page.objects.filter(status='published', department__is_active=True).count(),
        'news': latest_news.count(),
        'files': StoredFile.objects.filter(is_public=True, department__is_active=True).count(),
    }
    return render(request, 'home.html', {
        'org_settings': org_settings,
        'departments': departments,
        'latest_news': latest_news,
        'stats': stats,
    })


def search_view(request, dept_slug=None):
    """Searches published pages, active non-expired news, and public files (global or single dept)."""
    query = request.GET.get('q', '').strip()
    scope_dept = get_object_or_404(Department, slug=dept_slug, is_active=True) if dept_slug else None
    pages, news_items, files = [], [], []
    if query:
        today = timezone.now().date()
        pq = Page.objects.filter(status='published', department__is_active=True).select_related('department')
        nq = (
            NewsItem.objects.filter(is_active=True, department__is_active=True)
            .filter(Q(expiry_date__isnull=True) | Q(expiry_date__gte=today))
            .select_related('department')
        )
        fq = StoredFile.objects.filter(is_public=True, department__is_active=True).select_related('department')
        if scope_dept:
            pq = pq.filter(department=scope_dept)
            nq = nq.filter(department=scope_dept)
            fq = fq.filter(department=scope_dept)
        pages = list(pq.filter(Q(title__icontains=query) | Q(summary__icontains=query) | Q(html_content__icontains=query))[:25])
        news_items = list(nq.filter(Q(title__icontains=query) | Q(summary__icontains=query) | Q(body_html__icontains=query))[:25])
        files = list(fq.filter(Q(title__icontains=query) | Q(description__icontains=query) | Q(original_name__icontains=query))[:25])
    return render(request, 'search.html', {
        'query': query,
        'scope_dept': scope_dept,
        'pages': pages,
        'news_items': news_items,
        'files': files,
    })


@require_org_admin
def org_users_view(request):
    """Allows Org Admins to create accounts, edit full profiles, assign roles, reset passwords, and toggle active."""
    from django.contrib.auth.models import User
    from apps.accounts.models import UserProfile

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'create_user':
            username = request.POST.get('username', '').strip()
            password = request.POST.get('password', '')
            role = validate_choice(request.POST.get('role', 'dept_editor'), UserProfile.ROLE_CHOICES, 'dept_editor')
            dept_id = request.POST.get('department') or None
            dept = Department.objects.filter(pk=dept_id).first() if dept_id else None
            if not username or len(password) < 6:
                messages.error(request, 'Username and password (min 6 characters) are required.')
            elif role != UserProfile.ROLE_ORG_ADMIN and not dept:
                messages.error(request, 'Directorate Admin/Editor accounts must be assigned to a directorate.')
            elif User.objects.filter(username=username).exists():
                messages.error(request, f'Username "{username}" already exists.')
            else:
                u = User.objects.create_user(
                    username=username,
                    email=request.POST.get('email', '').strip(),
                    first_name=request.POST.get('first_name', '').strip(),
                    last_name=request.POST.get('last_name', '').strip(),
                    password=password,
                    is_staff=(role == UserProfile.ROLE_ORG_ADMIN),
                )
                UserProfile.objects.create(
                    user=u,
                    role=role,
                    department=dept if role != UserProfile.ROLE_ORG_ADMIN else None,
                    job_title=request.POST.get('job_title', '').strip(),
                    employee_id=request.POST.get('employee_id', '').strip(),
                    phone=request.POST.get('phone', '').strip(),
                    office_location=request.POST.get('office_location', '').strip(),
                    bio=request.POST.get('bio', '').strip(),
                )
                log_audit(request, 'user.create', 'User', u.username, f'role={role}', department=dept)
                messages.success(request, f'Created user "{username}".')
        elif action == 'update_user':
            u = get_object_or_404(User, pk=request.POST.get('user_id'))
            role = validate_choice(request.POST.get('role', 'dept_editor'), UserProfile.ROLE_CHOICES, 'dept_editor')
            dept_id = request.POST.get('department') or None
            dept = Department.objects.filter(pk=dept_id).first() if dept_id else None
            if role != UserProfile.ROLE_ORG_ADMIN and not dept:
                messages.error(request, 'Directorate Admin/Editor accounts must be assigned to a directorate.')
            else:
                u.first_name = request.POST.get('first_name', u.first_name).strip()
                u.last_name = request.POST.get('last_name', u.last_name).strip()
                u.email = request.POST.get('email', u.email).strip()
                if new_pw := request.POST.get('new_password', '').strip():
                    if len(new_pw) >= 6:
                        u.set_password(new_pw)
                    else:
                        messages.warning(request, 'Password unchanged (must be at least 6 characters).')
                u.save()
                profile, _ = UserProfile.objects.get_or_create(user=u)
                profile.role = role
                profile.department = dept if role != UserProfile.ROLE_ORG_ADMIN else None
                profile.job_title = request.POST.get('job_title', '').strip()
                profile.employee_id = request.POST.get('employee_id', '').strip()
                profile.phone = request.POST.get('phone', '').strip()
                profile.office_location = request.POST.get('office_location', '').strip()
                profile.bio = request.POST.get('bio', '').strip()
                profile.save()
                log_audit(request, 'user.update', 'User', u.username, f'role={role}', department=dept)
                messages.success(request, f'Updated account "{u.username}".')
        elif action == 'toggle_active':
            u = get_object_or_404(User, pk=request.POST.get('user_id'))
            if u.id == request.user.id:
                messages.error(request, 'You cannot deactivate your own active admin account.')
            else:
                u.is_active = not u.is_active
                u.save(update_fields=['is_active'])
                log_audit(request, 'user.toggle', 'User', u.username, f'is_active={u.is_active}')
                messages.success(request, f'"{u.username}" is now {"active" if u.is_active else "inactive"}.')
        return redirect('core:org_users')

    q = request.GET.get('q', '').strip()
    role_filter = request.GET.get('role', '').strip()
    dept_filter = request.GET.get('dept', '').strip()

    all_users_qs = User.objects.all().select_related('profile__department').order_by('username')
    user_stats = {
        'total': all_users_qs.count(),
        'active': all_users_qs.filter(is_active=True).count(),
        'org_admins': all_users_qs.filter(Q(is_superuser=True) | Q(profile__role=UserProfile.ROLE_ORG_ADMIN)).count(),
        'dept_staff': all_users_qs.filter(profile__role__in=[UserProfile.ROLE_DEPT_ADMIN, UserProfile.ROLE_DEPT_EDITOR]).count(),
    }

    users_qs = all_users_qs
    if q:
        users_qs = users_qs.filter(
            Q(username__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q) |
            Q(email__icontains=q) | Q(profile__job_title__icontains=q) | Q(profile__employee_id__icontains=q)
        )
    if role_filter:
        users_qs = users_qs.filter(profile__role=role_filter)
    if dept_filter:
        users_qs = users_qs.filter(profile__department__slug=dept_filter)

    return render(request, 'studio/org_users.html', {
        'users': users_qs,
        'user_stats': user_stats,
        'q': q,
        'role_filter': role_filter,
        'dept_filter': dept_filter,
        'departments': Department.objects.all().order_by('order', 'name'),
        'role_choices': UserProfile.ROLE_CHOICES,
    })


@require_org_admin
def org_home_editor(request):
    """Full-featured Visual Editor for the main organization landing page (/)."""
    org_settings = OrgSettings.get_solo()
    departments = Department.objects.filter(is_active=True).order_by('order', 'name')
    return render(request, 'studio/editor.html', {
        'is_org_home_editor': True,
        'org_settings': org_settings,
        'departments': departments,
        'dept_files': StoredFile.objects.filter(is_public=True, department__is_active=True).select_related('category', 'folder', 'department')[:500],
        'dept_pages': Page.objects.filter(status='published', department__is_active=True).select_related('department').order_by('department__code', 'title'),
        'revisions': [],
        'reusable_sections': [],
    })


@require_org_admin
@require_POST
def org_home_editor_save(request):
    org_settings = OrgSettings.get_solo()
    try:
        payload = json.loads(request.body.decode('utf-8'))
    except json.JSONDecodeError:
        return JsonResponse({'ok': False, 'error': 'Invalid JSON payload.'}, status=400)
    org_settings.home_html = sanitize_html(payload.get('html', ''))
    org_settings.home_css = sanitize_css(payload.get('css', ''))
    org_settings.home_builder_json = payload.get('project_data') if isinstance(payload.get('project_data'), dict) else {}
    if 'use_custom' in payload:
        org_settings.home_use_custom = bool(payload.get('use_custom'))
    elif 'status' in payload:
        org_settings.home_use_custom = payload.get('status') == 'published'
    else:
        org_settings.home_use_custom = True
    org_settings.save(update_fields=['home_html', 'home_css', 'home_builder_json', 'home_use_custom', 'updated_at'])
    log_audit(request, 'org.home.save', 'OrgSettings', 'Main Landing Page', f'use_custom={org_settings.home_use_custom}')
    return JsonResponse({
        'ok': True,
        'status': 'published' if org_settings.home_use_custom else 'draft',
        'use_custom': org_settings.home_use_custom,
        'updated_at': timezone.localtime(org_settings.updated_at).strftime('%H:%M:%S'),
    })


@require_org_admin
@require_POST
def org_home_editor_reset(request):
    org_settings = OrgSettings.get_solo()
    org_settings.home_use_custom = False
    org_settings.save(update_fields=['home_use_custom', 'updated_at'])
    log_audit(request, 'org.home.reset', 'OrgSettings', 'Main Landing Page', 'Switched back to default auto-generated layout')
    messages.success(request, 'Main page switched back to the default layout. Your custom draft is still preserved.')
    return redirect('core:org_settings')


@login_required
def org_dashboard(request):
    if not is_org_admin(request.user):
        profile = get_user_profile(request.user)
        if profile and profile.department:
            return redirect('departments:studio_dashboard', dept_slug=profile.department.slug)
        messages.warning(request, 'Your account is not assigned to a department portal.')
        return redirect('core:home')
    departments = Department.objects.all().order_by('order', 'name')
    common_nav = CommonTopNavItem.objects.all().order_by('order', 'id')
    org_settings = OrgSettings.get_solo()
    return render(request, 'studio/org_dashboard.html', {
        'departments': departments,
        'common_nav': common_nav,
        'org_settings': org_settings,
    })


@require_org_admin
def org_settings_view(request):
    org_settings = OrgSettings.get_solo()
    if request.method == 'POST':
        action = request.POST.get('action', 'save_settings')
        if action == 'save_settings':
            org_settings.org_name = request.POST.get('org_name', org_settings.org_name).strip()
            org_settings.short_name = request.POST.get('short_name', org_settings.short_name).strip()
            org_settings.tagline = request.POST.get('tagline', '').strip()

            org_settings.primary_color = validate_hex_color(request.POST.get('primary_color'), org_settings.primary_color)
            org_settings.accent_color = validate_hex_color(request.POST.get('accent_color'), org_settings.accent_color)
            org_settings.topbar_bg_color = validate_hex_color(request.POST.get('topbar_bg_color'), org_settings.topbar_bg_color)
            org_settings.footer_bg_color = validate_hex_color(request.POST.get('footer_bg_color'), org_settings.footer_bg_color)

            # Only update legacy default-home hero/directory fields when they were actually submitted
            if 'hero_title' in request.POST:
                org_settings.hero_badge_text = request.POST.get('hero_badge_text', '').strip()
                org_settings.hero_title = request.POST.get('hero_title', '').strip()
                org_settings.hero_subtitle = request.POST.get('hero_subtitle', '').strip()
                org_settings.hero_style = validate_choice(
                    request.POST.get('hero_style', ''), OrgSettings.HERO_STYLES, org_settings.hero_style
                )
                org_settings.hero_cta_primary_text = request.POST.get('hero_cta_primary_text', '').strip()
                org_settings.hero_cta_primary_url = validate_safe_url(request.POST.get('hero_cta_primary_url'), '#departments')
                org_settings.hero_cta_secondary_text = request.POST.get('hero_cta_secondary_text', '').strip()
                org_settings.hero_cta_secondary_url = validate_safe_url(request.POST.get('hero_cta_secondary_url'), '/accounts/login/')
                org_settings.show_hero_stats = request.POST.get('show_hero_stats') == 'on'

                org_settings.departments_section_title = request.POST.get('departments_section_title', '').strip() or 'Department Web Portals'
                org_settings.departments_section_subtitle = request.POST.get('departments_section_subtitle', '').strip()
                try:
                    cols = int(request.POST.get('departments_grid_cols', 3))
                    org_settings.departments_grid_cols = cols if cols in (2, 3, 4) else 3
                    org_settings.org_news_max_items = max(2, min(20, int(request.POST.get('org_news_max_items', 8))))
                except ValueError:
                    pass
                org_settings.show_org_news = request.POST.get('show_org_news') == 'on'

            org_settings.announcement_text = request.POST.get('announcement_text', '').strip()
            org_settings.announcement_active = request.POST.get('announcement_active') == 'on'
            ann_style = request.POST.get('announcement_style', 'warning')
            if ann_style in dict(OrgSettings.ANNOUNCEMENT_STYLES):
                org_settings.announcement_style = ann_style

            org_settings.contact_email = request.POST.get('contact_email', '').strip()
            org_settings.contact_phone = request.POST.get('contact_phone', '').strip()
            org_settings.address = request.POST.get('address', '').strip()
            org_settings.footer_text = request.POST.get('footer_text', '').strip()
            org_settings.custom_css = sanitize_css(request.POST.get('custom_css', ''))

            try:
                if request.POST.get('clear_logo') == 'on':
                    org_settings.logo.delete(save=False)
                    org_settings.logo = None
                elif 'logo' in request.FILES:
                    validate_image_upload(request.FILES['logo'])
                    org_settings.logo = request.FILES['logo']

                if request.POST.get('clear_hero_image') == 'on':
                    org_settings.hero_image.delete(save=False)
                    org_settings.hero_image = None
                elif 'hero_image' in request.FILES:
                    validate_image_upload(request.FILES['hero_image'])
                    org_settings.hero_image = request.FILES['hero_image']
            except ValidationError as exc:
                messages.error(request, str(exc.message))
                return redirect('core:org_settings')

            org_settings.save()
            log_audit(request, 'org.settings.update', 'OrgSettings', org_settings.org_name, 'Updated organization settings')
            messages.success(request, 'Organization settings saved and applied live.')

        elif action == 'add_nav':
            label = request.POST.get('label', '').strip()
            url = validate_safe_url(request.POST.get('url', '') or '#', '#')
            parent_id = request.POST.get('parent') or None
            parent = CommonTopNavItem.objects.filter(pk=parent_id).first() if parent_id else None
            if label:
                try:
                    order_val = int(request.POST.get('order') or 0)
                except ValueError:
                    order_val = 0
                item = CommonTopNavItem.objects.create(
                    parent=parent,
                    label=label,
                    url=url,
                    icon=request.POST.get('icon', '').strip(),
                    order=order_val,
                    open_in_new_tab=request.POST.get('open_in_new_tab') == 'on',
                    is_active=True,
                )
                log_audit(request, 'org.nav.create', 'CommonTopNavItem', item.label, item.url)
                messages.success(request, f'Added "{label}" to Common Top Navbar.')
            else:
                messages.error(request, 'Please provide a label for the navbar item.')

        elif action == 'edit_nav':
            item = get_object_or_404(CommonTopNavItem, pk=request.POST.get('item_id'))
            parent_id = request.POST.get('parent') or None
            new_parent = CommonTopNavItem.objects.filter(pk=parent_id).exclude(pk=item.pk).first() if parent_id else None
            # Prevent circular ancestry
            cur = new_parent
            is_cycle = False
            while cur is not None:
                if cur.pk == item.pk:
                    is_cycle = True
                    break
                cur = cur.parent
            if is_cycle:
                messages.error(request, 'Cannot place an item inside its own submenu.')
            else:
                item.parent = new_parent
                item.label = request.POST.get('label', item.label).strip()
                item.url = validate_safe_url(request.POST.get('url', item.url) or '#', '#')
                item.icon = request.POST.get('icon', '').strip()
                try:
                    item.order = int(request.POST.get('order') or 0)
                except ValueError:
                    pass
                item.open_in_new_tab = request.POST.get('open_in_new_tab') == 'on'
                item.save()
                log_audit(request, 'org.nav.update', 'CommonTopNavItem', item.label, item.url)
                messages.success(request, f'Updated navbar item "{item.label}".')

        elif action == 'promote_nav':
            item = get_object_or_404(CommonTopNavItem, pk=request.POST.get('item_id'))
            item.parent = None
            item.save(update_fields=['parent'])
            log_audit(request, 'org.nav.promote', 'CommonTopNavItem', item.label)
            messages.success(request, f'Moved "{item.label}" to top-level.')

        elif action == 'delete_nav':
            item = CommonTopNavItem.objects.filter(pk=request.POST.get('item_id')).first()
            if item:
                lbl = item.label
                item.delete()
                log_audit(request, 'org.nav.delete', 'CommonTopNavItem', lbl)
                messages.success(request, f'Navbar item "{lbl}" removed.')

        elif action == 'toggle_nav':
            item = get_object_or_404(CommonTopNavItem, pk=request.POST.get('item_id'))
            item.is_active = not item.is_active
            item.save()
            log_audit(request, 'org.nav.toggle', 'CommonTopNavItem', item.label, f'is_active={item.is_active}')

        elif action == 'create_dept':
            name = request.POST.get('name', '').strip()
            code = request.POST.get('code', '').strip().upper()
            if name and code:
                try:
                    dept = Department.objects.create(
                        name=name,
                        slug=make_unique_slug(Department, name),
                        code=code,
                        short_description=request.POST.get('short_description', '').strip(),
                        icon=request.POST.get('icon', 'bi-building').strip() or 'bi-building',
                        primary_color=validate_hex_color(request.POST.get('primary_color'), '#0f3a6d'),
                    )
                    log_audit(request, 'department.create', 'Department', f'{dept.name} ({dept.code})', department=dept)
                    messages.success(request, f'Created department portal "{dept.name}".')
                    return redirect('departments:studio_dashboard', dept_slug=dept.slug)
                except IntegrityError:
                    messages.error(request, f'A directorate named "{name}" or with code "{code}" already exists.')

        return redirect('core:org_settings')

    all_nav = list(CommonTopNavItem.objects.all().select_related('parent').order_by('order', 'id'))
    # Build indented flat list preserving multi-level hierarchy for easy admin viewing
    by_parent = {}
    for n in all_nav:
        by_parent.setdefault(n.parent_id, []).append(n)
    nav_tree_flat = []
    def _walk(pid, depth=0):
        for node in by_parent.get(pid, []):
            node.tree_depth = depth
            node.indent_px = depth * 22
            node.has_children = bool(by_parent.get(node.id))
            nav_tree_flat.append(node)
            _walk(node.id, depth + 1)
    _walk(None, 0)

    departments = Department.objects.all().order_by('order', 'name')
    return render(request, 'studio/org_settings.html', {
        'org_settings': org_settings,
        'common_nav': nav_tree_flat,
        'all_nav_options': nav_tree_flat,
        'departments': departments,
    })
