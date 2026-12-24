from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone


class NewsItem(models.Model):
    CATEGORY_CHOICES = [
        ('notice', 'Notice'),
        ('event', 'Event'),
        ('update', 'Update'),
        ('policy', 'Policy'),
        ('alert', 'Urgent Alert'),
    ]

    LINK_TYPES = [
        ('detail', 'Full News Detail Page'),
        ('page', 'Department Page'),
        ('file', 'Department File Store Link'),
        ('url', 'External / Custom URL'),
    ]

    department = models.ForeignKey(
        'departments.Department',
        on_delete=models.CASCADE,
        related_name='news_items',
    )
    title = models.CharField(max_length=200)
    summary = models.CharField(max_length=320, blank=True)
    body_html = models.TextField(blank=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='notice')
    is_pinned = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    publish_date = models.DateField(default=timezone.now)
    expiry_date = models.DateField(null=True, blank=True)

    link_type = models.CharField(max_length=16, choices=LINK_TYPES, default='detail')
    target_page = models.ForeignKey(
        'pages.Page',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='+',
    )
    target_file = models.ForeignKey(
        'filestore.StoredFile',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='+',
    )
    external_url = models.CharField(max_length=255, blank=True)

    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-is_pinned', '-publish_date', '-created_at']
        verbose_name = 'News Item'
        verbose_name_plural = 'News Items'

    def __str__(self):
        return f"{self.department.code}: {self.title}"

    def clean(self):
        if self.target_page_id and self.target_page.department_id != self.department_id:
            raise ValidationError({'target_page': 'Target page must belong to this department.'})
        if self.target_file_id and self.target_file.department_id != self.department_id:
            raise ValidationError({'target_file': 'Target file must belong to this department.'})

    @property
    def badge_class(self):
        return {
            'notice': 'bg-primary',
            'event': 'bg-success',
            'update': 'bg-info text-dark',
            'policy': 'bg-secondary',
            'alert': 'bg-danger',
        }.get(self.category, 'bg-primary')

    def get_url(self):
        from apps.core.security import validate_safe_url
        if self.link_type == 'page' and self.target_page_id:
            return self.target_page.get_absolute_url()
        if self.link_type == 'file' and self.target_file_id:
            return self.target_file.get_public_url()
        if self.link_type == 'url' and self.external_url:
            return validate_safe_url(self.external_url, '#')
        return reverse('departments:news_detail', kwargs={
            'dept_slug': self.department.slug,
            'news_id': self.id,
        })
