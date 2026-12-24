import json
from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Max, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.html import escape
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from apps.accounts.permissions import (
    require_department_access,
    require_department_admin,
    user_can_manage_department,
)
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
from apps.filestore.models import FileCategory, FileFolder, StoredFile
from apps.navigation.models import DeptLeftMenuItem, DeptTopNavItem
from apps.news.models import NewsItem
from apps.pages.models import Page, PageRevision, ReusableSection
from apps.pages.sanitizer import sanitize_html
from .models import Department


def _check_portal_available(request, department):
    """Enforces inactive/maintenance mode across ALL public department views."""
    can_manage = user_can_manage_department(request.user, department)
    if (not department.is_active or department.is_maintenance) and not can_manage:
        return render(request, 'department/maintenance.html', {'department': department}, status=503)
    return None


def _nav_item_visible(item, can_manage: bool) -> bool:
    """Hides links to draft/archived pages or private files from public visitors."""
    if not item.is_active:
        return False
    if can_manage:
        return True
    if item.link_type == 'page' and item.target_page_id and item.target_page.status != 'published':
        return False
    if item.link_type == 'file' and item.target_file_id and not item.target_file.is_public:
        return False
    return True


def _filter_nav_tree(items, can_manage: bool):
    result = []
    for item in items:
        active_children = [
            c for c in item.children.all()
            if _nav_item_visible(c, can_manage)
        ]
        item.active_children = active_children
        if _nav_item_visible(item, can_manage) or active_children:
            result.append(item)
    return result


def _portal_context(department, request, active_page=None, active_section=None):
    """Shared public context strictly scoped to ONE department."""
    today = timezone.now().date()
    can_manage = user_can_manage_department(request.user, department)
    raw_top_nav = (
        DeptTopNavItem.objects.filter(department=department, parent__isnull=True, is_active=True)
        .prefetch_related('children__target_page', 'children__target_file')
        .select_related('target_page', 'target_file')
    )
    raw_left_menu = (
        DeptLeftMenuItem.objects.filter(department=department, parent__isnull=True, is_active=True)
        .prefetch_related('children__target_page', 'children__target_file')
        .select_related('target_page', 'target_file')
    )
    ticker_news = (
        NewsItem.objects.filter(department=department, is_active=True)
        .filter(Q(expiry_date__isnull=True) | Q(expiry_date__gte=today))
        .select_related('target_page', 'target_file')[: department.news_ticker_max_items]
    )
    return {
        'department': department,
        'dept_top_nav': _filter_nav_tree(raw_top_nav, can_manage),
        'dept_left_menu': _filter_nav_tree(raw_left_menu, can_manage),
        'ticker_news': ticker_news,
        'active_page': active_page,
        'active_section': active_section,
        'can_manage_dept': can_manage,
    }


def portal_home(request, dept_slug):
    department = get_object_or_404(Department, slug=dept_slug)
    blocked = _check_portal_available(request, department)
    if blocked:
        return blocked

    page = None
    if department.default_page_id and department.default_page.status == 'published':
        page = department.default_page
    if not page:
        page = (
            Page.objects.filter(department=department, is_homepage=True, status='published').first()
            or Page.objects.filter(department=department, status='published').first()
        )
    ctx = _portal_context(department, request, active_page=page, active_section='home')
    ctx['page'] = page
    return render(request, 'department/page.html', ctx)


def page_detail(request, dept_slug, page_slug):
    department = get_object_or_404(Department, slug=dept_slug)
    blocked = _check_portal_available(request, department)
    if blocked:
        return blocked
    can_manage = user_can_manage_department(request.user, department)
    qs = Page.objects.filter(department=department, slug=page_slug)
    if not can_manage:
        qs = qs.filter(status='published')
    page = get_object_or_404(qs)
    ctx = _portal_context(department, request, active_page=page, active_section='page')
    ctx['page'] = page
    return render(request, 'department/page.html', ctx)


def news_list(request, dept_slug):
    department = get_object_or_404(Department, slug=dept_slug)
    blocked = _check_portal_available(request, department)
    if blocked:
        return blocked
    today = timezone.now().date()
    category = request.GET.get('category', '').strip()
    news_qs = (
        NewsItem.objects.filter(department=department, is_active=True)
        .filter(Q(expiry_date__isnull=True) | Q(expiry_date__gte=today))
    )
    if category:
        news_qs = news_qs.filter(category=category)
    ctx = _portal_context(department, request, active_section='news')
    ctx['news_items'] = news_qs
    ctx['selected_category'] = category
    ctx['categories'] = NewsItem.CATEGORY_CHOICES
    return render(request, 'department/news_list.html', ctx)


def news_detail(request, dept_slug, news_id):
    department = get_object_or_404(Department, slug=dept_slug)
    blocked = _check_portal_available(request, department)
    if blocked:
        return blocked
    can_manage = user_can_manage_department(request.user, department)
    qs = NewsItem.objects.filter(pk=news_id, department=department)
    if not can_manage:
        today = timezone.now().date()
        qs = qs.filter(is_active=True).filter(Q(expiry_date__isnull=True) | Q(expiry_date__gte=today))
    item = get_object_or_404(qs)
    ctx = _portal_context(department, request, active_section='news')
    ctx['news_item'] = item
    return render(request, 'department/news_detail.html', ctx)


def public_files(request, dept_slug):
    department = get_object_or_404(Department, slug=dept_slug)
    blocked = _check_portal_available(request, department)
    if blocked:
        return blocked
    folder_id = request.GET.get('folder')
    cat_slug = request.GET.get('category', '').strip()
    query = request.GET.get('q', '').strip()

    folders = FileFolder.objects.filter(department=department, parent__isnull=True)
    current_folder = None
    files_qs = StoredFile.objects.filter(department=department, is_public=True).select_related('folder', 'category')

    if folder_id:
        current_folder = get_object_or_404(FileFolder, pk=folder_id, department=department)
        files_qs = files_qs.filter(folder=current_folder)
        folders = FileFolder.objects.filter(department=department, parent=current_folder)

    if cat_slug:
        files_qs = files_qs.filter(category__slug=cat_slug)
    if query:
        files_qs = files_qs.filter(
            Q(title__icontains=query) | Q(description__icontains=query) | Q(original_name__icontains=query)
        )

    categories = FileCategory.objects.filter(department=department)
    ctx = _portal_context(department, request, active_section='files')
    ctx.update({
        'folders': folders,
        'current_folder': current_folder,
        'files': files_qs,
        'categories': categories,
        'selected_category': cat_slug,
        'search_query': query,
    })
    return render(request, 'department/files.html', ctx)


# ============================================================================
# STRICTLY ISOLATED DEPARTMENT STUDIO (Requires matching dept or Org Admin)
# ============================================================================

@require_department_access
def studio_dashboard(request, dept_slug):
    department = request.department
    recent_pages = Page.objects.filter(department=department).order_by('-updated_at')[:6]
    recent_news = NewsItem.objects.filter(department=department).order_by('-created_at')[:5]
    recent_files = StoredFile.objects.filter(department=department).order_by('-created_at')[:5]
    stats = {
        'pages_total': Page.objects.filter(department=department).count(),
        'pages_published': Page.objects.filter(department=department, status='published').count(),
        'nav_top': DeptTopNavItem.objects.filter(department=department).count(),
        'nav_left': DeptLeftMenuItem.objects.filter(department=department).count(),
        'news_count': NewsItem.objects.filter(department=department, is_active=True).count(),
        'files_count': StoredFile.objects.filter(department=department).count(),
        'folders_count': FileFolder.objects.filter(department=department).count(),
    }
    return render(request, 'studio/dashboard.html', {
        'department': department,
        'stats': stats,
        'recent_pages': recent_pages,
        'recent_news': recent_news,
        'recent_files': recent_files,
        'studio_tab': 'dashboard',
    })


@require_department_admin
def studio_settings(request, dept_slug):
    department = request.department
    dept_pages = Page.objects.filter(department=department, status='published')
    if request.method == 'POST':
        department.name = request.POST.get('name', department.name).strip()
        department.short_description = request.POST.get('short_description', '').strip()
        department.icon = request.POST.get('icon', 'bi-building').strip() or 'bi-building'
        department.is_maintenance = request.POST.get('is_maintenance') == 'on'

        department.primary_color = validate_hex_color(request.POST.get('primary_color'), department.primary_color)
        department.secondary_color = validate_hex_color(request.POST.get('secondary_color'), department.secondary_color)
        department.accent_color = validate_hex_color(request.POST.get('accent_color'), department.accent_color)

        department.hero_badge = request.POST.get('hero_badge', '').strip()
        department.hero_title = request.POST.get('hero_title', department.name).strip()
        department.hero_subtitle = request.POST.get('hero_subtitle', '').strip()
        department.hero_style = validate_choice(
            request.POST.get('hero_style', ''), Department.HERO_STYLE_CHOICES, department.hero_style
        )
        department.hero_gradient = validate_choice(
            request.POST.get('hero_gradient', ''), Department.HERO_GRADIENT_CHOICES, department.hero_gradient
        )
        department.hero_height = validate_choice(
            request.POST.get('hero_height', ''), Department.HERO_HEIGHT_CHOICES, department.hero_height
        )
        try:
            department.hero_overlay_opacity = max(0.0, min(0.95, float(request.POST.get('hero_overlay_opacity', 0.55))))
        except ValueError:
            pass
        department.hero_cta_text = request.POST.get('hero_cta_text', '').strip()
        department.hero_cta_url = validate_safe_url(request.POST.get('hero_cta_url'), '')

        department.show_left_menu = request.POST.get('show_left_menu') == 'on'
        department.show_news_sidebar = request.POST.get('show_news_sidebar') == 'on'
        department.left_menu_title = request.POST.get('left_menu_title', 'Quick Navigation').strip()
        department.news_sidebar_title = request.POST.get('news_sidebar_title', 'Latest News').strip()
        department.news_pause_on_hover = request.POST.get('news_pause_on_hover') == 'on'
        try:
            department.news_ticker_speed = max(8, min(120, int(request.POST.get('news_ticker_speed', 28))))
            department.news_ticker_max_items = max(1, min(30, int(request.POST.get('news_ticker_max_items', 10))))
        except ValueError:
            pass

        default_page_id = request.POST.get('default_page')
        if default_page_id:
            department.default_page = Page.objects.filter(pk=default_page_id, department=department).first()
        else:
            department.default_page = None

        department.custom_css = sanitize_css(request.POST.get('custom_css', ''))
        department.footer_note = request.POST.get('footer_note', '').strip()
        department.seo_title = request.POST.get('seo_title', '').strip()
        department.seo_description = request.POST.get('seo_description', '').strip()

        try:
            if 'logo' in request.FILES:
                validate_image_upload(request.FILES['logo'])
                department.logo = request.FILES['logo']
            if 'hero_image' in request.FILES:
                validate_image_upload(request.FILES['hero_image'])
                department.hero_image = request.FILES['hero_image']
        except ValidationError as exc:
            messages.error(request, str(exc.message))
            return redirect('departments:studio_settings', dept_slug=department.slug)

        department.save()
        log_audit(request, 'dept.settings.update', 'Department', department.name,
                  f'maintenance={department.is_maintenance}', department=department)
        messages.success(request, f'Portal settings saved for {department.name}.')
        return redirect('departments:studio_settings', dept_slug=department.slug)

    return render(request, 'studio/settings.html', {
        'department': department,
        'dept_pages': dept_pages,
        'hero_gradients': Department.HERO_GRADIENT_CHOICES,
        'hero_styles': Department.HERO_STYLE_CHOICES,
        'hero_heights': Department.HERO_HEIGHT_CHOICES,
        'studio_tab': 'settings',
    })


# ---------------- PAGES & ELEMENTOR-STYLE VISUAL EDITOR ----------------

@require_department_access
def studio_pages(request, dept_slug):
    department = request.department
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'create':
            title = request.POST.get('title', '').strip()
            raw_slug = request.POST.get('slug') or title
            if title:
                slug = make_unique_slug(Page, raw_slug, {'department': department})
                safe_title = escape(title)
                page = Page.objects.create(
                    department=department,
                    title=title,
                    slug=slug,
                    summary=request.POST.get('summary', '').strip(),
                    status=request.POST.get('status', 'draft'),
                    is_homepage=request.POST.get('is_homepage') == 'on',
                    html_content=f'<div class="py-3"><h2>{safe_title}</h2><p class="text-muted">Start dragging Bootstrap blocks from the left panel to build this page.</p></div>',
                    created_by=request.user,
                    updated_by=request.user,
                )
                if page.is_homepage:
                    department.default_page = page
                    department.save(update_fields=['default_page'])
                log_audit(request, 'page.create', 'Page', page.title, f'slug={page.slug}', department=department)
                messages.success(request, f'Created page "{page.title}". Opening visual editor…')
                return redirect('departments:page_editor', dept_slug=department.slug, page_id=page.id)
        elif action == 'edit':
            item = get_object_or_404(Model, pk=request.POST.get('item_id'), department=department)
            label = request.POST.get('label', item.label).strip()
            link_type = request.POST.get('link_type', item.link_type)
            page_id = request.POST.get('target_page') or None
            file_id = request.POST.get('target_file') or None
            if label:
                item.label = label
                item.icon = request.POST.get('icon', '').strip()
                item.link_type = link_type
                item.target_page = Page.objects.filter(pk=page_id, department=department).first() if (link_type == 'page' and page_id) else None
                item.target_file = StoredFile.objects.filter(pk=file_id, department=department).first() if (link_type == 'file' and file_id) else None
                item.external_url = validate_safe_url(request.POST.get('external_url', ''), '') if link_type == 'url' else ''
                item.open_in_new_tab = request.POST.get('open_in_new_tab') == 'on'
                if menu_type == 'left':
                    item.is_section_header = request.POST.get('is_section_header') == 'on'
                item.save()
                log_audit(request, f'nav.{menu_type}.update', Model.__name__, item.label, department=department)
                messages.success(request, f'Updated "{item.label}".')
        elif action == 'delete':
            page = get_object_or_404(Page, pk=request.POST.get('page_id'), department=department)
            title = page.title
            page.delete()
            log_audit(request, 'page.delete', 'Page', title, department=department)
            messages.success(request, f'Deleted page "{title}".')
        elif action == 'toggle_status':
            page = get_object_or_404(Page, pk=request.POST.get('page_id'), department=department)
            page.status = 'draft' if page.status == 'published' else 'published'
            page.updated_by = request.user
            page.save()
            log_audit(request, f'page.{page.status}', 'Page', page.title, department=department)
            messages.success(request, f'"{page.title}" is now {page.get_status_display()}.')
        elif action == 'set_home':
            page = get_object_or_404(Page, pk=request.POST.get('page_id'), department=department)
            page.is_homepage = True
            page.save()
            # Keep default_page synced with is_homepage so there is one source of truth
            department.default_page = page
            department.save(update_fields=['default_page'])
            log_audit(request, 'page.set_home', 'Page', page.title, department=department)
            messages.success(request, f'"{page.title}" set as department homepage.')
        elif action == 'duplicate':
            orig = get_object_or_404(Page, pk=request.POST.get('page_id'), department=department)
            new_slug = make_unique_slug(Page, f'{orig.slug}-copy', {'department': department})
            copy_pg = Page.objects.create(
                department=department,
                title=f'{orig.title} (Copy)',
                slug=new_slug,
                summary=orig.summary,
                status='draft',
                html_content=orig.html_content,
                css_content=orig.css_content,
                builder_json=orig.builder_json,
                created_by=request.user,
                updated_by=request.user,
            )
            log_audit(request, 'page.duplicate', 'Page', copy_pg.title, f'from={orig.slug}', department=department)
            messages.success(request, f'Duplicated "{orig.title}".')
        return redirect('departments:studio_pages', dept_slug=department.slug)

    pages = Page.objects.filter(department=department).order_by('-is_homepage', '-updated_at')
    return render(request, 'studio/pages.html', {
        'department': department,
        'pages': pages,
        'studio_tab': 'pages',
    })


@require_department_access
def page_editor(request, dept_slug, page_id):
    department = request.department
    page = get_object_or_404(Page, pk=page_id, department=department)
    revisions = PageRevision.objects.filter(page=page)[:20]
    reusable_sections = ReusableSection.objects.filter(department=department)
    dept_files = StoredFile.objects.filter(department=department).select_related('category', 'folder')[:500]
    dept_pages = Page.objects.filter(department=department).exclude(pk=page.pk).order_by('title')
    return render(request, 'studio/editor.html', {
        'department': department,
        'page': page,
        'revisions': revisions,
        'reusable_sections': reusable_sections,
        'dept_files': dept_files,
        'dept_pages': dept_pages,
    })


@require_department_access
@require_POST
def page_editor_save(request, dept_slug, page_id):
    department = request.department
    page = get_object_or_404(Page, pk=page_id, department=department)
    try:
        payload = json.loads(request.body.decode('utf-8'))
    except json.JSONDecodeError:
        return JsonResponse({'ok': False, 'error': 'Invalid JSON payload.'}, status=400)

    raw_html = payload.get('html', '')
    css = sanitize_css(payload.get('css', ''))
    builder_json = payload.get('project_data', {})
    status = payload.get('status')
    title = (payload.get('title') or '').strip()
    summary = payload.get('summary')
    note = (payload.get('note') or 'Saved via Visual Editor').strip()
    save_revision = payload.get('save_revision', True)

    if title:
        page.title = title
    if summary is not None:
        page.summary = summary.strip()[:320]
    if status in ('draft', 'published', 'archived'):
        page.status = status
    page.html_content = sanitize_html(raw_html)
    page.css_content = css
    page.builder_json = builder_json
    page.updated_by = request.user
    page.save()

    rev_num = None
    if save_revision:
        max_ver = page.revisions.aggregate(m=Max('version_number'))['m'] or 0
        rev_num = max_ver + 1
        PageRevision.objects.create(
            page=page,
            version_number=rev_num,
            title=page.title,
            html_content=page.html_content,
            css_content=page.css_content,
            builder_json=page.builder_json,
            note=note[:200],
            saved_by=request.user,
        )
        # Keep revision count bounded via PAGE_MAX_REVISIONS in .env
        max_revs = getattr(settings, 'PAGE_MAX_REVISIONS', 30)
        if max_revs > 0:
            old_ids = list(page.revisions.order_by('-version_number').values_list('id', flat=True)[max_revs:])
            if old_ids:
                PageRevision.objects.filter(id__in=old_ids).delete()

    log_audit(request, f'page.{page.status}' if status == 'published' else 'page.save',
              'Page', page.title, f'rev={rev_num}', department=department)

    return JsonResponse({
        'ok': True,
        'status': page.status,
        'revision': rev_num,
        'updated_at': page.updated_at.strftime('%H:%M:%S'),
        'public_url': page.get_absolute_url(),
    })


@require_department_access
@require_POST
def page_revision_restore(request, dept_slug, page_id, rev_id):
    department = request.department
    page = get_object_or_404(Page, pk=page_id, department=department)
    rev = get_object_or_404(PageRevision, pk=rev_id, page=page)
    page.title = rev.title
    page.html_content = rev.html_content
    page.css_content = sanitize_css(rev.css_content)
    page.builder_json = rev.builder_json
    page.updated_by = request.user
    page.save()
    log_audit(request, 'page.restore', 'Page', page.title, f'restored v{rev.version_number}', department=department)
    messages.success(request, f'Restored version v{rev.version_number}.')
    return redirect('departments:page_editor', dept_slug=department.slug, page_id=page.id)


@require_department_access
@require_POST
def save_reusable_section(request, dept_slug):
    department = request.department
    try:
        payload = json.loads(request.body.decode('utf-8'))
    except json.JSONDecodeError:
        return JsonResponse({'ok': False, 'error': 'Invalid JSON'}, status=400)
    name = (payload.get('name') or '').strip()
    html = sanitize_html(payload.get('html', ''))
    css = sanitize_css(payload.get('css', ''))
    category = (payload.get('category') or 'Saved Sections').strip()
    if not name or not html:
        return JsonResponse({'ok': False, 'error': 'Name and content are required.'}, status=400)
    sec = ReusableSection.objects.create(
        department=department,
        name=name,
        category=category,
        html_content=html,
        css_content=css,
        created_by=request.user,
    )
    log_audit(request, 'section.create', 'ReusableSection', sec.name, department=department)
    return JsonResponse({'ok': True, 'id': sec.id, 'name': sec.name, 'category': sec.category})


# ---------------- NAVIGATION MANAGER (TOP NAV & LEFT MENU) ----------------

@require_department_access
def studio_nav(request, dept_slug):
    department = request.department
    if request.method == 'POST':
        action = request.POST.get('action')
        menu_type = request.POST.get('menu_type', 'top')
        Model = DeptTopNavItem if menu_type == 'top' else DeptLeftMenuItem

        if action == 'add':
            label = request.POST.get('label', '').strip()
            link_type = request.POST.get('link_type', 'page')
            parent_id = request.POST.get('parent') or None
            page_id = request.POST.get('target_page') or None
            file_id = request.POST.get('target_file') or None

            parent = Model.objects.filter(pk=parent_id, department=department).first() if parent_id else None
            target_page = Page.objects.filter(pk=page_id, department=department).first() if page_id else None
            target_file = StoredFile.objects.filter(pk=file_id, department=department).first() if file_id else None

            if label:
                max_order = Model.objects.filter(department=department).aggregate(m=Max('order'))['m'] or 0
                kwargs = dict(
                    department=department,
                    parent=parent,
                    label=label,
                    icon=request.POST.get('icon', '').strip(),
                    link_type=link_type,
                    target_page=target_page if link_type == 'page' else None,
                    target_file=target_file if link_type == 'file' else None,
                    external_url=validate_safe_url(request.POST.get('external_url', ''), '') if link_type == 'url' else '',
                    open_in_new_tab=request.POST.get('open_in_new_tab') == 'on',
                    order=max_order + 1,
                    is_active=True,
                )
                if menu_type == 'left':
                    kwargs['is_section_header'] = request.POST.get('is_section_header') == 'on'
                item = Model.objects.create(**kwargs)
                log_audit(request, f'nav.{menu_type}.create', Model.__name__, item.label, department=department)
                messages.success(request, f'Added "{label}" to {"Top Navbar" if menu_type == "top" else "Left Menu"}.')
        elif action == 'edit':
            item = get_object_or_404(Model, pk=request.POST.get('item_id'), department=department)
            label = request.POST.get('label', item.label).strip()
            link_type = request.POST.get('link_type', item.link_type)
            page_id = request.POST.get('target_page') or None
            file_id = request.POST.get('target_file') or None
            if label:
                item.label = label
                item.icon = request.POST.get('icon', '').strip()
                item.link_type = link_type
                item.target_page = Page.objects.filter(pk=page_id, department=department).first() if (link_type == 'page' and page_id) else None
                item.target_file = StoredFile.objects.filter(pk=file_id, department=department).first() if (link_type == 'file' and file_id) else None
                item.external_url = validate_safe_url(request.POST.get('external_url', ''), '') if link_type == 'url' else ''
                item.open_in_new_tab = request.POST.get('open_in_new_tab') == 'on'
                if menu_type == 'left':
                    item.is_section_header = request.POST.get('is_section_header') == 'on'
                item.save()
                log_audit(request, f'nav.{menu_type}.update', Model.__name__, item.label, department=department)
                messages.success(request, f'Updated "{item.label}".')
        elif action == 'delete':
            item = Model.objects.filter(pk=request.POST.get('item_id'), department=department).first()
            if item:
                lbl = item.label
                item.delete()
                log_audit(request, f'nav.{menu_type}.delete', Model.__name__, lbl, department=department)
                messages.success(request, 'Navigation item deleted.')
        elif action == 'toggle':
            item = get_object_or_404(Model, pk=request.POST.get('item_id'), department=department)
            item.is_active = not item.is_active
            item.save()
            log_audit(request, f'nav.{menu_type}.toggle', Model.__name__, item.label, f'is_active={item.is_active}', department=department)
        return redirect('departments:studio_nav', dept_slug=department.slug)

    top_items = DeptTopNavItem.objects.filter(department=department).select_related('parent', 'target_page', 'target_file')
    left_items = DeptLeftMenuItem.objects.filter(department=department).select_related('parent', 'target_page', 'target_file')
    pages = Page.objects.filter(department=department).order_by('title')
    files = StoredFile.objects.filter(department=department).order_by('title')

    return render(request, 'studio/navigation.html', {
        'department': department,
        'top_items': top_items,
        'left_items': left_items,
        'top_roots': [i for i in top_items if not i.parent_id],
        'left_roots': [i for i in left_items if not i.parent_id],
        'pages': pages,
        'files': files,
        'studio_tab': 'nav',
    })


@require_department_access
@require_POST
def studio_nav_reorder(request, dept_slug):
    department = request.department
    try:
        payload = json.loads(request.body.decode('utf-8'))
        menu_type = payload.get('menu_type', 'top')
        order_ids = payload.get('ids', [])
    except json.JSONDecodeError:
        return JsonResponse({'ok': False}, status=400)
    Model = DeptTopNavItem if menu_type == 'top' else DeptLeftMenuItem
    if not isinstance(order_ids, list):
        return JsonResponse({'ok': False, 'error': 'Invalid ids list'}, status=400)
    clean_ids = []
    for raw in order_ids:
        try:
            clean_ids.append(int(raw))
        except (TypeError, ValueError):
            continue
    for idx, item_id in enumerate(clean_ids):
        Model.objects.filter(pk=item_id, department=department).update(order=idx)
    log_audit(request, f'nav.{menu_type}.reorder', Model.__name__, f'{len(clean_ids)} items', department=department)
    return JsonResponse({'ok': True})


# ---------------- LATEST NEWS MANAGER ----------------

@require_department_access
def studio_news(request, dept_slug):
    department = request.department
    if request.method == 'POST':
        action = request.POST.get('action')
        if action in ('create', 'update'):
            title = request.POST.get('title', '').strip()
            link_type = request.POST.get('link_type', 'detail')
            page_id = request.POST.get('target_page') or None
            file_id = request.POST.get('target_file') or None
            target_page = Page.objects.filter(pk=page_id, department=department).first() if page_id else None
            target_file = StoredFile.objects.filter(pk=file_id, department=department).first() if file_id else None

            if title:
                if action == 'update':
                    item = get_object_or_404(NewsItem, pk=request.POST.get('news_id'), department=department)
                else:
                    item = NewsItem(department=department, created_by=request.user)
                item.title = title
                item.summary = request.POST.get('summary', '').strip()
                item.body_html = sanitize_html(request.POST.get('body_html', ''))
                item.category = request.POST.get('category', 'notice')
                item.is_pinned = request.POST.get('is_pinned') == 'on'
                item.is_active = request.POST.get('is_active', 'on') == 'on'
                pub = request.POST.get('publish_date')
                exp = request.POST.get('expiry_date')
                if pub:
                    item.publish_date = pub
                item.expiry_date = exp or None
                item.link_type = link_type
                item.target_page = target_page if link_type == 'page' else None
                item.target_file = target_file if link_type == 'file' else None
                item.external_url = validate_safe_url(request.POST.get('external_url', ''), '') if link_type == 'url' else ''
                item.save()
                log_audit(request, f'news.{action}', 'NewsItem', item.title, department=department)
                messages.success(request, f'News item "{item.title}" saved.')
        elif action == 'edit':
            item = get_object_or_404(Model, pk=request.POST.get('item_id'), department=department)
            label = request.POST.get('label', item.label).strip()
            link_type = request.POST.get('link_type', item.link_type)
            page_id = request.POST.get('target_page') or None
            file_id = request.POST.get('target_file') or None
            if label:
                item.label = label
                item.icon = request.POST.get('icon', '').strip()
                item.link_type = link_type
                item.target_page = Page.objects.filter(pk=page_id, department=department).first() if (link_type == 'page' and page_id) else None
                item.target_file = StoredFile.objects.filter(pk=file_id, department=department).first() if (link_type == 'file' and file_id) else None
                item.external_url = validate_safe_url(request.POST.get('external_url', ''), '') if link_type == 'url' else ''
                item.open_in_new_tab = request.POST.get('open_in_new_tab') == 'on'
                if menu_type == 'left':
                    item.is_section_header = request.POST.get('is_section_header') == 'on'
                item.save()
                log_audit(request, f'nav.{menu_type}.update', Model.__name__, item.label, department=department)
                messages.success(request, f'Updated "{item.label}".')
        elif action == 'delete':
            item = NewsItem.objects.filter(pk=request.POST.get('news_id'), department=department).first()
            if item:
                lbl = item.title
                item.delete()
                log_audit(request, 'news.delete', 'NewsItem', lbl, department=department)
                messages.success(request, 'News item deleted.')
        elif action == 'toggle_active':
            item = get_object_or_404(NewsItem, pk=request.POST.get('news_id'), department=department)
            item.is_active = not item.is_active
            item.save()
            log_audit(request, 'news.toggle', 'NewsItem', item.title, f'is_active={item.is_active}', department=department)
        return redirect('departments:studio_news', dept_slug=department.slug)

    news_items = NewsItem.objects.filter(department=department).select_related('target_page', 'target_file')
    pages = Page.objects.filter(department=department).order_by('title')
    files = StoredFile.objects.filter(department=department).order_by('title')
    return render(request, 'studio/news.html', {
        'department': department,
        'news_items': news_items,
        'categories': NewsItem.CATEGORY_CHOICES,
        'pages': pages,
        'files': files,
        'studio_tab': 'news',
    })


# ---------------- DEPARTMENT FILE STORE ----------------

@require_department_access
def studio_files(request, dept_slug):
    department = request.department
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'upload':
            uploaded = request.FILES.get('file')
            if uploaded:
                try:
                    validate_uploaded_file(uploaded)
                except ValidationError as exc:
                    log_audit(request, 'file.upload_blocked', 'StoredFile', uploaded.name,
                              str(exc.message), department=department, status='denied')
                    messages.error(request, str(exc.message))
                    return redirect('departments:studio_files', dept_slug=department.slug)

                folder_id = request.POST.get('folder') or None
                cat_id = request.POST.get('category') or None
                folder = FileFolder.objects.filter(pk=folder_id, department=department).first() if folder_id else None
                category = FileCategory.objects.filter(pk=cat_id, department=department).first() if cat_id else None
                title = (request.POST.get('title') or uploaded.name).strip()
                sf = StoredFile.objects.create(
                    department=department,
                    folder=folder,
                    category=category,
                    title=title,
                    description=request.POST.get('description', '').strip(),
                    alt_text=request.POST.get('alt_text', '').strip(),
                    file=uploaded,
                    original_name=uploaded.name,
                    mime_type=uploaded.content_type or '',
                    is_public=request.POST.get('is_public') == 'on',
                    uploaded_by=request.user,
                )
                log_audit(request, 'file.upload', 'StoredFile', sf.title,
                          f'type={sf.file_type}, public={sf.is_public}', department=department)
                messages.success(request, f'Uploaded "{sf.title}" to department file store.')
        elif action == 'create_folder':
            name = request.POST.get('name', '').strip()
            parent_id = request.POST.get('parent') or None
            parent = FileFolder.objects.filter(pk=parent_id, department=department).first() if parent_id else None
            if name:
                base_slug = slugify(name) or 'folder'
                folder, created = FileFolder.objects.get_or_create(
                    department=department,
                    parent=parent,
                    slug=base_slug,
                    defaults={
                        'name': name,
                        'description': request.POST.get('description', '').strip(),
                        'created_by': request.user,
                    },
                )
                if created:
                    log_audit(request, 'folder.create', 'FileFolder', name, department=department)
                    messages.success(request, f'Created folder "{name}".')
                else:
                    messages.warning(request, f'Folder "{name}" already exists in this location.')
        elif action == 'delete_folder':
            f = FileFolder.objects.filter(pk=request.POST.get('folder_id'), department=department).first()
            if f:
                lbl = f.name
                f.delete()
                log_audit(request, 'folder.delete', 'FileFolder', lbl, department=department)
                messages.success(request, 'Folder removed.')
        elif action == 'create_category':
            name = request.POST.get('name', '').strip()
            if name:
                cat, created = FileCategory.objects.get_or_create(
                    department=department,
                    slug=slugify(name) or 'category',
                    defaults={
                        'name': name,
                        'color': request.POST.get('color', 'primary'),
                        'description': request.POST.get('description', '').strip(),
                    },
                )
                if created:
                    log_audit(request, 'category.create', 'FileCategory', name, department=department)
                messages.success(request, f'Created category "{name}".')
        elif action == 'delete_category':
            cat = FileCategory.objects.filter(pk=request.POST.get('category_id'), department=department).first()
            if cat:
                lbl = cat.name
                cat.delete()
                log_audit(request, 'category.delete', 'FileCategory', lbl, department=department)
            messages.success(request, 'Category deleted.')
        elif action == 'toggle_public':
            sf = get_object_or_404(StoredFile, pk=request.POST.get('file_id'), department=department)
            sf.is_public = not sf.is_public
            sf.save()
            log_audit(request, 'file.visibility', 'StoredFile', sf.title, f'is_public={sf.is_public}', department=department)
        elif action == 'delete_file':
            sf = get_object_or_404(StoredFile, pk=request.POST.get('file_id'), department=department)
            lbl = sf.title
            sf.delete()  # post_delete signal cleans physical file on disk
            log_audit(request, 'file.delete', 'StoredFile', lbl, department=department)
            messages.success(request, 'File deleted.')
        return redirect('departments:studio_files', dept_slug=department.slug)

    folder_id = request.GET.get('folder')
    cat_slug = request.GET.get('category', '').strip()
    query = request.GET.get('q', '').strip()

    all_folders = FileFolder.objects.filter(department=department).select_related('parent')
    categories = FileCategory.objects.filter(department=department)
    files_qs = StoredFile.objects.filter(department=department).select_related('folder', 'category')

    current_folder = None
    if folder_id:
        current_folder = get_object_or_404(FileFolder, pk=folder_id, department=department)
        files_qs = files_qs.filter(folder=current_folder)
    if cat_slug:
        files_qs = files_qs.filter(category__slug=cat_slug)
    if query:
        files_qs = files_qs.filter(Q(title__icontains=query) | Q(original_name__icontains=query))

    return render(request, 'studio/files.html', {
        'department': department,
        'all_folders': all_folders,
        'categories': categories,
        'color_choices': FileCategory.COLOR_CHOICES,
        'files': files_qs,
        'current_folder': current_folder,
        'selected_category': cat_slug,
        'search_query': query,
        'studio_tab': 'files',
    })


@require_department_access
def api_files_list(request, dept_slug):
    department = request.department
    file_type = request.GET.get('type', '').strip()
    qs = StoredFile.objects.filter(department=department).select_related('folder', 'category')
    if file_type:
        qs = qs.filter(file_type=file_type)
    data = [
        {
            'id': f.id,
            'title': f.title,
            'url': f.get_public_url(),
            'type': f.file_type,
            'size': f.size_display,
            'folder': f.folder.name if f.folder else 'Root',
            'category': f.category.name if f.category else 'Uncategorized',
            'alt': f.alt_text or f.title,
            'is_public': f.is_public,
        }
        for f in qs[:200]
    ]
    return JsonResponse({'files': data})


@require_department_access
@require_POST
def api_files_upload(request, dept_slug):
    department = request.department
    uploaded = request.FILES.get('files[]') or request.FILES.get('file')
    if not uploaded:
        return JsonResponse({'error': 'No file provided'}, status=400)
    try:
        validate_uploaded_file(uploaded)
    except ValidationError as exc:
        log_audit(request, 'file.upload_blocked', 'StoredFile', uploaded.name,
                  str(exc.message), department=department, status='denied')
        return JsonResponse({'error': str(exc.message)}, status=400)

    # Respect explicit visibility flag from editor upload bar (defaults to private-safe if explicitly '0')
    is_public = request.POST.get('is_public', '1') in ('1', 'true', 'on', 'True')
    sf = StoredFile.objects.create(
        department=department,
        title=uploaded.name,
        file=uploaded,
        original_name=uploaded.name,
        mime_type=uploaded.content_type or '',
        is_public=is_public,
        uploaded_by=request.user,
    )
    log_audit(request, 'file.upload', 'StoredFile', sf.title, f'via editor, public={is_public}', department=department)
    return JsonResponse({
        'data': [{
            'src': sf.get_public_url(),
            'name': sf.title,
            'type': 'image' if sf.file_type == 'image' else sf.file_type,
            'size': sf.size_display,
            'url': sf.get_public_url(),
            'is_public': is_public,
        }]
    })
