from django.contrib import admin
from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'actor_username', 'department', 'action', 'target_type', 'target_label', 'status', 'ip_address')
    list_filter = ('status', 'action', 'department', 'target_type')
    search_fields = ('actor_username', 'target_label', 'details', 'ip_address')
    readonly_fields = ('timestamp', 'actor', 'actor_username', 'department', 'action', 'target_type', 'target_label', 'details', 'ip_address', 'status')
