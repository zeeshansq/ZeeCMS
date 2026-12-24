from django.contrib import admin
from .models import OrgSettings, CommonTopNavItem


@admin.register(OrgSettings)
class OrgSettingsAdmin(admin.ModelAdmin):
    list_display = ('org_name', 'short_name', 'hero_style', 'announcement_active', 'updated_at')


@admin.register(CommonTopNavItem)
class CommonTopNavItemAdmin(admin.ModelAdmin):
    list_display = ('label', 'url', 'order', 'is_active', 'open_in_new_tab')
    list_editable = ('order', 'is_active')
