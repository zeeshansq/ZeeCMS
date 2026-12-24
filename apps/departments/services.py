"""Business logic layer for department portals, pages, menus, news, and file stores.

Keeping business rules in ``services.py`` lets both Django HTML views and the
versioned JSON API (``/api/v1/``) share identical validation, isolation, revision
pruning, and audit-logging behavior without duplication.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db.models import Max, Q
from django.utils import timezone
from django.utils.html import escape

from apps.audit.utils import log_audit
from apps.core.security import (
    make_unique_slug,
    sanitize_css,
    validate_uploaded_file,
)
from apps.filestore.models import FileCategory, FileFolder, StoredFile
from apps.navigation.models import DeptLeftMenuItem, DeptTopNavItem
from apps.news.models import NewsItem
from apps.pages.models import Page, PageRevision
from apps.pages.sanitizer import sanitize_html


# ---------------------------------------------------------------------------
# Navigation Visibility & Tree Filtering
# ---------------------------------------------------------------------------

def is_nav_item_visible(item, can_manage: bool) -> bool:
    """Returns False when a nav item targets a draft page or private file for public visitors."""
    if not item.is_active:
        return False
    if can_manage:
        return True
    if item.link_type == 'page' and item.target_page_id and item.target_page.status != 'published':
        return False
    if item.link_type == 'file' and item.target_file_id and not item.target_file.is_public:
        return False
    return True


def filter_nav_tree(items, can_manage: bool) -> list:
    """Filters inactive, draft, and private targets and attaches ``active_children``."""
    visible = []
    for item in items:
        active_children = [c for c in item.children.all() if is_nav_item_visible(c, can_manage)]
        item.active_children = active_children
        if is_nav_item_visible(item, can_manage) or active_children:
            visible.append(item)
    return visible


def get_active_news(department, limit: int | None = None, category: str = ''):
    """Returns non-expired active news items strictly scoped to ``department``."""
    today = timezone.now().date()
    qs = (
        NewsItem.objects.filter(department=department, is_active=True)
        .filter(Q(expiry_date__isnull=True) | Q(expiry_date__gte=today))
        .select_related('target_page', 'target_file')
    )
    if category:
        qs = qs.filter(category=category)
    return qs[:limit] if limit is not None else qs


# ---------------------------------------------------------------------------
# Pages & Revisions
# ---------------------------------------------------------------------------

def create_department_page(department, *, title: str, slug: str = '', summary: str = '',
                           status: str = 'draft', is_homepage: bool = False,
                           user=None, request=None) -> Page:
    """Creates a new isolated page with a collision-proof slug and escaped starter markup."""
    clean_title = (title or '').strip()
    if not clean_title:
        raise ValidationError('Page title is required.')
    safe_status = status if status in ('draft', 'published', 'archived') else 'draft'
    unique_slug = make_unique_slug(Page, slug or clean_title, {'department': department})
    page = Page.objects.create(
        department=department,
        title=clean_title,
        slug=unique_slug,
        summary=(summary or '').strip()[:320],
        status=safe_status,
        is_homepage=is_homepage,
        html_content=(
            f'<div class="py-3"><h2>{escape(clean_title)}</h2>'
            f'<p class="text-muted">Start dragging Bootstrap blocks from the left panel to build this page.</p></div>'
        ),
        created_by=user,
        updated_by=user,
    )
    if page.is_homepage:
        department.default_page = page
        department.save(update_fields=['default_page'])
    log_audit(request, 'page.create', 'Page', page.title, f'slug={page.slug}', department=department, actor=user)
    return page


def save_page_content(page: Page, *, html: str, css: str = '', project_data=None,
                      title: str = '', summary=None, status: str | None = None,
                      note: str = 'Saved via Visual Editor', save_revision: bool = True,
                      user=None, request=None) -> tuple[Page, int | None]:
    """Sanitizes and persists editor content, optionally creating & pruning revisions."""
    if title and title.strip():
        page.title = title.strip()[:180]
    if summary is not None:
        page.summary = summary.strip()[:320]
    if status in ('draft', 'published', 'archived'):
        page.status = status
    page.html_content = sanitize_html(html)
    page.css_content = sanitize_css(css)
    page.builder_json = project_data if isinstance(project_data, dict) else {}
    page.updated_by = user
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
            note=(note or 'Saved via Visual Editor').strip()[:200],
            saved_by=user,
        )
        max_revs = getattr(settings, 'PAGE_MAX_REVISIONS', 30)
        if max_revs > 0:
            old_ids = list(page.revisions.order_by('-version_number').values_list('id', flat=True)[max_revs:])
            if old_ids:
                PageRevision.objects.filter(id__in=old_ids).delete()

    action = f'page.{page.status}' if status == 'published' else 'page.save'
    log_audit(request, action, 'Page', page.title, f'rev={rev_num}', department=page.department, actor=user)
    return page, rev_num


# ---------------------------------------------------------------------------
# File Store
# ---------------------------------------------------------------------------

def store_department_file(department, uploaded_file, *, title: str = '', folder=None,
                          category=None, description: str = '', alt_text: str = '',
                          is_public: bool = True, user=None, request=None, source: str = 'studio') -> StoredFile:
    """Validates and stores an uploaded file strictly inside ``department``."""
    try:
        validate_uploaded_file(uploaded_file)
    except ValidationError as exc:
        log_audit(request, 'file.upload_blocked', 'StoredFile', getattr(uploaded_file, 'name', 'unknown'),
                  str(exc.message), department=department, status='denied', actor=user)
        raise

    sf = StoredFile.objects.create(
        department=department,
        folder=folder,
        category=category,
        title=(title or uploaded_file.name).strip()[:160],
        description=(description or '').strip(),
        alt_text=(alt_text or '').strip()[:200],
        file=uploaded_file,
        original_name=uploaded_file.name,
        mime_type=getattr(uploaded_file, 'content_type', '') or '',
        is_public=is_public,
        uploaded_by=user,
    )
    log_audit(request, 'file.upload', 'StoredFile', sf.title,
              f'via {source}, public={is_public}', department=department, actor=user)
    return sf


def get_department_stats(department) -> dict:
    """Aggregates studio dashboard metrics for a single department."""
    return {
        'pages_total': Page.objects.filter(department=department).count(),
        'pages_published': Page.objects.filter(department=department, status='published').count(),
        'nav_top': DeptTopNavItem.objects.filter(department=department).count(),
        'nav_left': DeptLeftMenuItem.objects.filter(department=department).count(),
        'news_count': NewsItem.objects.filter(department=department, is_active=True).count(),
        'files_count': StoredFile.objects.filter(department=department).count(),
        'folders_count': FileFolder.objects.filter(department=department).count(),
        'categories_count': FileCategory.objects.filter(department=department).count(),
    }
