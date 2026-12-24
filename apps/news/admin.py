from django.contrib import admin
from .models import NewsItem


@admin.register(NewsItem)
class NewsItemAdmin(admin.ModelAdmin):
    list_display = ('title', 'department', 'category', 'is_pinned', 'is_active', 'publish_date')
    list_filter = ('department', 'category', 'is_pinned', 'is_active')
    search_fields = ('title', 'summary')
