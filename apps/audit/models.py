from django.contrib.auth.models import User
from django.db import models


class AuditLog(models.Model):
    STATUS_CHOICES = [
        ('success', 'Success'),
        ('denied', 'Denied'),
        ('error', 'Error'),
    ]

    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='audit_logs')
    actor_username = models.CharField(max_length=150, blank=True)
    department = models.ForeignKey(
        'departments.Department',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs',
    )
    action = models.CharField(max_length=60, db_index=True)
    target_type = models.CharField(max_length=60, blank=True)
    target_label = models.CharField(max_length=200, blank=True)
    details = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='success')

    class Meta:
        ordering = ['-timestamp']
        verbose_name = 'Audit Log'
        verbose_name_plural = 'Audit Logs'

    def __str__(self):
        who = self.actor_username or 'anonymous'
        dept = self.department.code if self.department_id and self.department else 'ORG'
        return f"[{self.timestamp:%Y-%m-%d %H:%M}] {who} ({dept}) {self.action}: {self.target_label}"

    @property
    def badge_class(self):
        if self.status == 'denied':
            return 'bg-danger'
        if self.status == 'error':
            return 'bg-warning text-dark'
        if 'delete' in self.action:
            return 'bg-danger-subtle text-danger border'
        if 'publish' in self.action or 'upload' in self.action or 'create' in self.action:
            return 'bg-success-subtle text-success border'
        if 'login' in self.action:
            return 'bg-info-subtle text-info-emphasis border'
        return 'bg-secondary-subtle text-secondary border'
