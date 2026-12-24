from django.contrib.auth.models import User
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify


class Page(models.Model):
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('published', 'Published'),
        ('archived', 'Archived'),
    ]

    department = models.ForeignKey(
        'departments.Department',
        on_delete=models.CASCADE,
        related_name='pages',
    )
    title = models.CharField(max_length=180)
    slug = models.SlugField(max_length=180)
    summary = models.CharField(max_length=320, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    html_content = models.TextField(blank=True)
    css_content = models.TextField(blank=True)
    builder_json = models.JSONField(default=dict, blank=True)
    is_homepage = models.BooleanField(default=False)
    show_title_banner = models.BooleanField(default=True)
    meta_description = models.CharField(max_length=300, blank=True)

    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pages_created',
    )
    updated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pages_updated',
    )
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-is_homepage', 'title']
        unique_together = ('department', 'slug')
        verbose_name = 'Page'
        verbose_name_plural = 'Pages'

    def __str__(self):
        return f"{self.department.code}: {self.title}"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        if self.status == 'published' and not self.published_at:
            self.published_at = timezone.now()
        super().save(*args, **kwargs)
        if self.is_homepage:
            Page.objects.filter(department=self.department, is_homepage=True).exclude(pk=self.pk).update(is_homepage=False)

    def get_absolute_url(self):
        return reverse('departments:page_detail', kwargs={
            'dept_slug': self.department.slug,
            'page_slug': self.slug,
        })


class PageRevision(models.Model):
    page = models.ForeignKey(Page, on_delete=models.CASCADE, related_name='revisions')
    version_number = models.PositiveIntegerField(default=1)
    title = models.CharField(max_length=180)
    html_content = models.TextField(blank=True)
    css_content = models.TextField(blank=True)
    builder_json = models.JSONField(default=dict, blank=True)
    note = models.CharField(max_length=200, blank=True)
    saved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-version_number', '-created_at']
        verbose_name = 'Page Revision'
        verbose_name_plural = 'Page Revisions'

    def __str__(self):
        return f"{self.page.title} v{self.version_number}"


class ReusableSection(models.Model):
    department = models.ForeignKey(
        'departments.Department',
        on_delete=models.CASCADE,
        related_name='reusable_sections',
    )
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=60, default='Saved Sections')
    html_content = models.TextField()
    css_content = models.TextField(blank=True)
    builder_json = models.JSONField(default=dict, blank=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['category', 'name']
        verbose_name = 'Reusable Section'
        verbose_name_plural = 'Reusable Sections'

    def __str__(self):
        return f"{self.department.code}: {self.name}"
