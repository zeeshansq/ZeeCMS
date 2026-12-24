from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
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
            url = validate_safe_url(request.POST.get('url', ''), '')
            if label and url:
                try:
                    order_val = int(request.POST.get('order') or 0)
                except ValueError:
                    order_val = 0
                item = CommonTopNavItem.objects.create(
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
                messages.error(request, 'Please provide a valid label and safe URL (http/https or relative path).')

        elif action == 'edit_nav':
            item = get_object_or_404(CommonTopNavItem, pk=request.POST.get('item_id'))
            item.label = request.POST.get('label', item.label).strip()
            item.url = validate_safe_url(request.POST.get('url', item.url), item.url)
            item.icon = request.POST.get('icon', '').strip()
            try:
                item.order = int(request.POST.get('order') or 0)
            except ValueError:
                pass
            item.open_in_new_tab = request.POST.get('open_in_new_tab') == 'on'
            item.save()
            log_audit(request, 'org.nav.update', 'CommonTopNavItem', item.label, item.url)
            messages.success(request, f'Updated navbar item "{item.label}".')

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

    common_nav = CommonTopNavItem.objects.all().order_by('order', 'id')
    departments = Department.objects.all().order_by('order', 'name')
    return render(request, 'studio/org_settings.html', {
        'org_settings': org_settings,
        'common_nav': common_nav,
        'departments': departments,
    })
