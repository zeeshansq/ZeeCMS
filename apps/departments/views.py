import json
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Max, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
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
)
from apps.filestore.models import FileCategory, FileFolder, StoredFile
from apps.navigation.models import DeptLeftMenuItem, DeptTopNavItem
from apps.news.models import NewsItem
from apps.pages.models import Page, PageRevision, ReusableSection
from apps.pages.sanitizer import sanitize_html
from .models import Department
from .services import (
    create_department_page,
    filter_nav_tree,
    get_active_news,
    get_department_stats,
    save_page_content,
    store_department_file,
)


def _check_portal_available(request, department):
    """Enforces inactive/maintenance mode across ALL public department views."""
    if (not department.is_active or department.is_maintenance) and not user_can_manage_department(request.user, department):
        return render(request, 'department/maintenance.html', {'department': department}, status=503)
    return None


def _portal_context(department, request, active_page=None, active_section=None):
    """Shared public context strictly scoped to ONE department."""
    can_manage = user_can_manage_department(request.user, department)
    raw_top = (
        DeptTopNavItem.objects.filter(department=department, parent__isnull=True, is_active=True)
        .prefetch_related('children__target_page', 'children__target_file')
        .select_related('target_page', 'target_file')
    )
    raw_left = (
        DeptLeftMenuItem.objects.filter(department=department, parent__isnull=True, is_active=True)
        .prefetch_related('children__target_page', 'children__target_file')
        .select_related('target_page', 'target_file')
    )
    return {
        'department': department,
        'dept_top_nav': filter_nav_tree(raw_top, can_manage),
        'dept_left_menu': filter_nav_tree(raw_left, can_manage),
        'ticker_news': get_active_news(department, limit=department.news_ticker_max_items),
        'active_page': active_page,
        'active_section': active_section,
        'can_manage_dept': can_manage,
    }


def portal_home(request, dept_slug):
    department = get_object_or_404(Department, slug=dept_slug)
    if blocked := _check_portal_available(request, department):
        return blocked
    page = department.default_page if (department.default_page_id and department.default_page.status == 'published') else None
    if not page:
        page = (
            Page.objects.filter(department=department, is_homepage=True, status='published').first()
            or Page.objects.filter(department=department, status='published').first()
        )
    return render(request, 'department/page.html', {
        **_portal_context(department, request, active_page=page, active_section='home'),
        'page': page,
    })


def page_detail(request, dept_slug, page_slug):
    department = get_object_or_404(Department, slug=dept_slug)
    if blocked := _check_portal_available(request, department):
        return blocked
    qs = Page.objects.filter(department=department, slug=page_slug)
    if not user_can_manage_department(request.user, department):
        qs = qs.filter(status='published')
    page = get_object_or_404(qs)
    return render(request, 'department/page.html', {
        **_portal_context(department, request, active_page=page, active_section='page'),
        'page': page,
    })


def news_list(request, dept_slug):
    department = get_object_or_404(Department, slug=dept_slug)
    if blocked := _check_portal_available(request, department):
        return blocked
    category = request.GET.get('category', '').strip()
    return render(request, 'department/news_list.html', {
        **_portal_context(department, request, active_section='news'),
        'news_items': get_active_news(department, category=category),
        'selected_category': category,
        'categories': NewsItem.CATEGORY_CHOICES,
    })


def news_detail(request, dept_slug, news_id):
    department = get_object_or_404(Department, slug=dept_slug)
    if blocked := _check_portal_available(request, department):
        return blocked
    qs = NewsItem.objects.filter(pk=news_id, department=department)
    if not user_can_manage_department(request.user, department):
        today = timezone.now().date()
        qs = qs.filter(is_active=True).filter(Q(expiry_date__isnull=True) | Q(expiry_date__gte=today))
    return render(request, 'department/news_detail.html', {
        **_portal_context(department, request, active_section='news'),
        'news_item': get_object_or_404(qs),
    })


def public_files(request, dept_slug):
    department = get_object_or_404(Department, slug=dept_slug)
    if blocked := _check_portal_available(request, department):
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

    files_page = Paginator(files_qs, 25).get_page(request.GET.get('page'))
    return render(request, 'department/files.html', {
        **_portal_context(department, request, active_section='files'),
        'folders': folders,
        'current_folder': current_folder,
        'files': files_page,
        'page_obj': files_page,
        'categories': FileCategory.objects.filter(department=department),
        'selected_category': cat_slug,
        'search_query': query,
    })


# ============================================================================
# STRICTLY ISOLATED DEPARTMENT STUDIO
# ============================================================================

@require_department_access
def studio_dashboard(request, dept_slug):
    department = request.department
    return render(request, 'studio/dashboard.html', {
        'department': department,
        'stats': get_department_stats(department),
        'recent_pages': Page.objects.filter(department=department).order_by('-updated_at')[:6],
        'recent_news': NewsItem.objects.filter(department=department).order_by('-created_at')[:5],
        'recent_files': StoredFile.objects.filter(department=department).order_by('-created_at')[:5],
        'studio_tab': 'dashboard',
    })


@require_department_admin
def studio_settings(request, dept_slug):
    department = request.department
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
        department.hero_style = validate_choice(request.POST.get('hero_style', ''), Department.HERO_STYLE_CHOICES, department.hero_style)
        department.hero_gradient = validate_choice(request.POST.get('hero_gradient', ''), Department.HERO_GRADIENT_CHOICES, department.hero_gradient)
        department.hero_height = validate_choice(request.POST.get('hero_height', ''), Department.HERO_HEIGHT_CHOICES, department.hero_height)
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
        department.default_page = (
            Page.objects.filter(pk=default_page_id, department=department).first()
            if default_page_id else None
        )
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
        'dept_pages': Page.objects.filter(department=department, status='published'),
        'hero_gradients': Department.HERO_GRADIENT_CHOICES,
        'hero_styles': Department.HERO_STYLE_CHOICES,
        'hero_heights': Department.HERO_HEIGHT_CHOICES,
        'studio_tab': 'settings',
    })


# ---------------- PAGES & VISUAL EDITOR ----------------

@require_department_access
def studio_pages(request, dept_slug):
    department = request.department
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'create':
            try:
                page = create_department_page(
                    department,
                    title=request.POST.get('title', ''),
                    slug=request.POST.get('slug', ''),
                    summary=request.POST.get('summary', ''),
                    status=request.POST.get('status', 'draft'),
                    is_homepage=request.POST.get('is_homepage') == 'on',
                    user=request.user,
                    request=request,
                )
                messages.success(request, f'Created page "{page.title}". Opening visual editor…')
                return redirect('departments:page_editor', dept_slug=department.slug, page_id=page.id)
            except ValidationError as exc:
                messages.error(request, str(exc.message))
        elif action == 'edit':
            page = get_object_or_404(Page, pk=request.POST.get('page_id'), department=department)
            new_title = request.POST.get('title', '').strip()
            if not new_title:
                messages.error(request, 'Page title cannot be empty.')
            else:
                # Intentionally keep page.slug unchanged so menus, bookmarks, and links never break.
                page.title = new_title
                page.summary = request.POST.get('summary', '').strip()
                page.status = validate_choice(request.POST.get('status', page.status), Page.STATUS_CHOICES, page.status)
                page.show_title_banner = request.POST.get('show_title_banner') == 'on'
                page.updated_by = request.user
                make_home = request.POST.get('is_homepage') == 'on'
                if make_home:
                    page.is_homepage = True
                page.save()
                if make_home:
                    department.default_page = page
                    department.save(update_fields=['default_page'])
                log_audit(request, 'page.update_meta', 'Page', page.title, f'slug={page.slug} (preserved)', department=department)
                messages.success(request, f'Updated details for "{page.title}". Its URL (/p/{page.slug}/) was preserved.')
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
            department.default_page = page
            department.save(update_fields=['default_page'])
            log_audit(request, 'page.set_home', 'Page', page.title, department=department)
            messages.success(request, f'"{page.title}" set as department homepage.')
        elif action == 'duplicate':
            orig = get_object_or_404(Page, pk=request.POST.get('page_id'), department=department)
            copy_pg = Page.objects.create(
                department=department,
                title=f'{orig.title} (Copy)',
                slug=make_unique_slug(Page, f'{orig.slug}-copy', {'department': department}),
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

    return render(request, 'studio/pages.html', {
        'department': department,
        'pages': Page.objects.filter(department=department).order_by('-is_homepage', '-updated_at'),
        'studio_tab': 'pages',
    })


@require_department_access
def page_editor(request, dept_slug, page_id):
    department = request.department
    page = get_object_or_404(Page, pk=page_id, department=department)
    return render(request, 'studio/editor.html', {
        'department': department,
        'page': page,
        'revisions': PageRevision.objects.filter(page=page)[:20],
        'reusable_sections': ReusableSection.objects.filter(department=department),
        'dept_files': StoredFile.objects.filter(department=department).select_related('category', 'folder')[:500],
        'dept_pages': Page.objects.filter(department=department).exclude(pk=page.pk).order_by('title'),
    })


@require_department_access
@require_POST
def page_editor_save(request, dept_slug, page_id):
    page = get_object_or_404(Page, pk=page_id, department=request.department)
    try:
        payload = json.loads(request.body.decode('utf-8'))
    except json.JSONDecodeError:
        return JsonResponse({'ok': False, 'error': 'Invalid JSON payload.'}, status=400)

    page, rev_num = save_page_content(
        page,
        html=payload.get('html', ''),
        css=payload.get('css', ''),
        project_data=payload.get('project_data', {}),
        title=payload.get('title', ''),
        summary=payload.get('summary'),
        status=payload.get('status'),
        note=payload.get('note', 'Saved via Visual Editor'),
        save_revision=payload.get('save_revision', True),
        user=request.user,
        request=request,
    )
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
    if not name or not html:
        return JsonResponse({'ok': False, 'error': 'Name and content are required.'}, status=400)
    sec = ReusableSection.objects.create(
        department=department,
        name=name,
        category=(payload.get('category') or 'Saved Sections').strip(),
        html_content=html,
        css_content=sanitize_css(payload.get('css', '')),
        created_by=request.user,
    )
    log_audit(request, 'section.create', 'ReusableSection', sec.name, department=department)
    return JsonResponse({'ok': True, 'id': sec.id, 'name': sec.name, 'category': sec.category})


# ---------------- NAVIGATION MANAGER ----------------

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
            if label:
                max_order = Model.objects.filter(department=department).aggregate(m=Max('order'))['m'] or 0
                kwargs = dict(
                    department=department,
                    parent=Model.objects.filter(pk=parent_id, department=department).first() if parent_id else None,
                    label=label,
                    icon=request.POST.get('icon', '').strip(),
                    link_type=link_type,
                    target_page=Page.objects.filter(pk=page_id, department=department).first() if (link_type == 'page' and page_id) else None,
                    target_file=StoredFile.objects.filter(pk=file_id, department=department).first() if (link_type == 'file' and file_id) else None,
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
            parent_id = request.POST.get('parent') or None
            if label:
                # Validate parent (same dept, not self, strictly 2-level tree)
                if parent_id:
                    new_parent = Model.objects.filter(pk=parent_id, department=department, parent__isnull=True).exclude(pk=item.pk).first()
                    if item.children.exists():
                        messages.warning(request, f'"{item.label}" has submenu items, so it must remain top-level.')
                    elif new_parent:
                        item.parent = new_parent
                    else:
                        messages.warning(request, 'Invalid parent selected; keeping current placement.')
                else:
                    item.parent = None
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
        elif action == 'set_parent':
            item = get_object_or_404(Model, pk=request.POST.get('item_id'), department=department)
            parent_id = request.POST.get('parent_id') or None
            if parent_id:
                if item.children.exists():
                    messages.warning(request, f'Move submenu items out of "{item.label}" before nesting it.')
                else:
                    new_parent = Model.objects.filter(pk=parent_id, department=department, parent__isnull=True).exclude(pk=item.pk).first()
                    if new_parent:
                        item.parent = new_parent
                        max_child_order = Model.objects.filter(department=department, parent=new_parent).aggregate(m=Max('order'))['m'] or 0
                        item.order = max_child_order + 1
                        item.save(update_fields=['parent', 'order'])
                        log_audit(request, f'nav.{menu_type}.nest', Model.__name__, item.label, f'under={new_parent.label}', department=department)
                        messages.success(request, f'Moved "{item.label}" under "{new_parent.label}".')
            else:
                item.parent = None
                max_root_order = Model.objects.filter(department=department, parent__isnull=True).aggregate(m=Max('order'))['m'] or 0
                item.order = max_root_order + 1
                item.save(update_fields=['parent', 'order'])
                log_audit(request, f'nav.{menu_type}.unnest', Model.__name__, item.label, department=department)
                messages.success(request, f'Promoted "{item.label}" to top-level.')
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

    def _build_tree(qs):
        items = list(qs.order_by('order', 'id'))
        by_parent = {}
        for i in items:
            by_parent.setdefault(i.parent_id, []).append(i)
        roots = by_parent.get(None, [])
        for r in roots:
            r.tree_children = by_parent.get(r.id, [])
        return roots

    top_roots = _build_tree(DeptTopNavItem.objects.filter(department=department).select_related('parent', 'target_page', 'target_file'))
    left_roots = _build_tree(DeptLeftMenuItem.objects.filter(department=department).select_related('parent', 'target_page', 'target_file'))
    return render(request, 'studio/navigation.html', {
        'department': department,
        'top_roots': top_roots,
        'left_roots': left_roots,
        'pages': Page.objects.filter(department=department).order_by('title'),
        'files': StoredFile.objects.filter(department=department).order_by('title'),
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
        return JsonResponse({'ok': False, 'error': 'Invalid JSON'}, status=400)
    if not isinstance(order_ids, list):
        return JsonResponse({'ok': False, 'error': 'Invalid ids list'}, status=400)
    Model = DeptTopNavItem if menu_type == 'top' else DeptLeftMenuItem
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
            if title:
                item = (
                    get_object_or_404(NewsItem, pk=request.POST.get('news_id'), department=department)
                    if action == 'update'
                    else NewsItem(department=department, created_by=request.user)
                )
                item.title = title
                item.summary = request.POST.get('summary', '').strip()
                item.body_html = sanitize_html(request.POST.get('body_html', ''))
                item.category = validate_choice(request.POST.get('category', 'notice'), NewsItem.CATEGORY_CHOICES, 'notice')
                item.is_pinned = request.POST.get('is_pinned') == 'on'
                item.is_active = request.POST.get('is_active') == 'on' if action == 'update' else request.POST.get('is_active', 'on') == 'on'
                if pub := request.POST.get('publish_date'):
                    item.publish_date = pub
                item.expiry_date = request.POST.get('expiry_date') or None
                item.link_type = link_type
                item.target_page = Page.objects.filter(pk=page_id, department=department).first() if (link_type == 'page' and page_id) else None
                item.target_file = StoredFile.objects.filter(pk=file_id, department=department).first() if (link_type == 'file' and file_id) else None
                item.external_url = validate_safe_url(request.POST.get('external_url', ''), '') if link_type == 'url' else ''
                item.save()
                log_audit(request, f'news.{action}', 'NewsItem', item.title, department=department)
                messages.success(request, f'News item "{item.title}" saved.')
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

    return render(request, 'studio/news.html', {
        'department': department,
        'news_items': NewsItem.objects.filter(department=department).select_related('target_page', 'target_file'),
        'categories': NewsItem.CATEGORY_CHOICES,
        'pages': Page.objects.filter(department=department).order_by('title'),
        'files': StoredFile.objects.filter(department=department).order_by('title'),
        'studio_tab': 'news',
    })


# ---------------- DEPARTMENT FILE STORE ----------------

@require_department_access
def studio_files(request, dept_slug):
    department = request.department
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'upload':
            uploads = request.FILES.getlist('file')
            if uploads:
                folder_id = request.POST.get('folder') or None
                cat_id = request.POST.get('category') or None
                folder = FileFolder.objects.filter(pk=folder_id, department=department).first() if folder_id else None
                category = FileCategory.objects.filter(pk=cat_id, department=department).first() if cat_id else None
                ok_count = 0
                for uploaded in uploads:
                    try:
                        store_department_file(
                            department,
                            uploaded,
                            title=request.POST.get('title', '') if len(uploads) == 1 else uploaded.name,
                            folder=folder,
                            category=category,
                            description=request.POST.get('description', ''),
                            alt_text=request.POST.get('alt_text', ''),
                            is_public=request.POST.get('is_public') == 'on',
                            user=request.user,
                            request=request,
                            source='studio',
                        )
                        ok_count += 1
                    except ValidationError as exc:
                        messages.error(request, f'{uploaded.name}: {exc.message}')
                if ok_count:
                    messages.success(request, f'Uploaded {ok_count} file(s) to department file store.')
        elif action == 'create_folder':
            name = request.POST.get('name', '').strip()
            parent_id = request.POST.get('parent') or None
            if name:
                folder, created = FileFolder.objects.get_or_create(
                    department=department,
                    parent=FileFolder.objects.filter(pk=parent_id, department=department).first() if parent_id else None,
                    slug=slugify(name) or 'folder',
                    defaults={'name': name, 'description': request.POST.get('description', '').strip(), 'created_by': request.user},
                )
                if created:
                    log_audit(request, 'folder.create', 'FileFolder', name, department=department)
                    messages.success(request, f'Created folder "{name}".')
                else:
                    messages.warning(request, f'Folder "{name}" already exists in this location.')
        elif action == 'delete_folder':
            if f := FileFolder.objects.filter(pk=request.POST.get('folder_id'), department=department).first():
                lbl = f.name
                f.delete()
                log_audit(request, 'folder.delete', 'FileFolder', lbl, department=department)
                messages.success(request, 'Folder removed.')
        elif action == 'create_category':
            name = request.POST.get('name', '').strip()
            if name:
                _, created = FileCategory.objects.get_or_create(
                    department=department,
                    slug=slugify(name) or 'category',
                    defaults={
                        'name': name,
                        'color': validate_choice(request.POST.get('color', 'primary'), FileCategory.COLOR_CHOICES, 'primary'),
                        'description': request.POST.get('description', '').strip(),
                    },
                )
                if created:
                    log_audit(request, 'category.create', 'FileCategory', name, department=department)
                messages.success(request, f'Created category "{name}".')
        elif action == 'delete_category':
            if cat := FileCategory.objects.filter(pk=request.POST.get('category_id'), department=department).first():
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
            sf.delete()
            log_audit(request, 'file.delete', 'StoredFile', lbl, department=department)
            messages.success(request, 'File deleted.')
        return redirect('departments:studio_files', dept_slug=department.slug)

    folder_id = request.GET.get('folder')
    cat_slug = request.GET.get('category', '').strip()
    query = request.GET.get('q', '').strip()
    files_qs = StoredFile.objects.filter(department=department).select_related('folder', 'category')
    current_folder = None
    if folder_id:
        current_folder = get_object_or_404(FileFolder, pk=folder_id, department=department)
        files_qs = files_qs.filter(folder=current_folder)
    if cat_slug:
        files_qs = files_qs.filter(category__slug=cat_slug)
    if query:
        files_qs = files_qs.filter(Q(title__icontains=query) | Q(original_name__icontains=query))

    files_page = Paginator(files_qs, 25).get_page(request.GET.get('page'))
    return render(request, 'studio/files.html', {
        'department': department,
        'all_folders': FileFolder.objects.filter(department=department).select_related('parent'),
        'categories': FileCategory.objects.filter(department=department),
        'color_choices': FileCategory.COLOR_CHOICES,
        'files': files_page,
        'page_obj': files_page,
        'current_folder': current_folder,
        'selected_category': cat_slug,
        'search_query': query,
        'studio_tab': 'files',
    })


@require_department_access
def api_files_list(request, dept_slug):
    qs = StoredFile.objects.filter(department=request.department).select_related('folder', 'category')
    if file_type := request.GET.get('type', '').strip():
        qs = qs.filter(file_type=file_type)
    return JsonResponse({
        'files': [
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
    })


@require_department_access
@require_POST
def api_files_upload(request, dept_slug):
    uploaded = request.FILES.get('files[]') or request.FILES.get('file')
    if not uploaded:
        return JsonResponse({'error': 'No file provided'}, status=400)
    is_public = request.POST.get('is_public', '1') in ('1', 'true', 'on', 'True')
    try:
        sf = store_department_file(
            request.department, uploaded, is_public=is_public,
            user=request.user, request=request, source='editor',
        )
    except ValidationError as exc:
        return JsonResponse({'error': str(exc.message)}, status=400)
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
