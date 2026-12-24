from django.contrib import admin
from .models import DeptTopNavItem, DeptLeftMenuItem


@admin.register(DeptTopNavItem)
class DeptTopNavItemAdmin(admin.ModelAdmin):
    list_display = ('label', 'department', 'parent', 'link_type', 'order', 'is_active')
    list_filter = ('department', 'link_type', 'is_active')


@admin.register(DeptLeftMenuItem)
class DeptLeftMenuItemAdmin(admin.ModelAdmin):
    list_display = ('label', 'department', 'parent', 'is_section_header', 'link_type', 'order', 'is_active')
    list_filter = ('department', 'is_section_header', 'is_active')
