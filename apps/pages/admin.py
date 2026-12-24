from django.contrib import admin
from .models import Page, PageRevision, ReusableSection


@admin.register(Page)
class PageAdmin(admin.ModelAdmin):
    list_display = ('title', 'department', 'slug', 'status', 'is_homepage', 'updated_at')
    list_filter = ('department', 'status', 'is_homepage')
    search_fields = ('title', 'slug', 'summary')


@admin.register(PageRevision)
class PageRevisionAdmin(admin.ModelAdmin):
    list_display = ('page', 'version_number', 'saved_by', 'created_at')
    list_filter = ('page__department',)


@admin.register(ReusableSection)
class ReusableSectionAdmin(admin.ModelAdmin):
    list_display = ('name', 'department', 'category', 'created_at')
    list_filter = ('department', 'category')
