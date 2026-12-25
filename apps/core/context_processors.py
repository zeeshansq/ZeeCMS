from django.conf import settings
from apps.core.models import OrgSettings, CommonTopNavItem
from apps.accounts.permissions import get_user_profile, is_org_admin


def _build_common_nav_tree(items):
    by_parent = {}
    for item in items:
        by_parent.setdefault(item.parent_id, []).append(item)
    for item in items:
        item.active_children = by_parent.get(item.id, [])
    return by_parent.get(None, [])


def global_portal_context(request):
    org_settings = None
    common_nav = []
    profile = None
    org_admin = False
    try:
        org_settings = OrgSettings.get_solo()
        all_items = list(CommonTopNavItem.objects.filter(is_active=True).order_by('order', 'id'))
        common_nav = _build_common_nav_tree(all_items)
    except Exception:
        pass
    if request.user.is_authenticated:
        try:
            profile = get_user_profile(request.user)
            org_admin = is_org_admin(request.user)
        except Exception:
            pass
    return {
        'org_settings': org_settings,
        'common_nav_items': common_nav,
        'user_profile': profile,
        'is_org_admin': org_admin,
        'show_demo_credentials': getattr(settings, 'SHOW_DEMO_CREDENTIALS', False),
    }
