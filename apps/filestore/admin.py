from django.contrib import admin
from .models import FileCategory, FileFolder, StoredFile


@admin.register(FileCategory)
class FileCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'department', 'color')
    list_filter = ('department', 'color')


@admin.register(FileFolder)
class FileFolderAdmin(admin.ModelAdmin):
    list_display = ('name', 'department', 'parent', 'created_at')
    list_filter = ('department',)


@admin.register(StoredFile)
class StoredFileAdmin(admin.ModelAdmin):
    list_display = ('title', 'department', 'folder', 'category', 'file_type', 'is_public', 'download_count', 'created_at')
    list_filter = ('department', 'file_type', 'is_public', 'category')
    search_fields = ('title', 'original_name', 'description')
