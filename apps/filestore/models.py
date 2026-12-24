import os
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils.text import slugify


class FileCategory(models.Model):
    COLOR_CHOICES = [
        ('primary', 'Blue'),
        ('secondary', 'Gray'),
        ('success', 'Green'),
        ('danger', 'Red'),
        ('warning', 'Amber'),
        ('info', 'Cyan'),
        ('dark', 'Dark'),
    ]

    department = models.ForeignKey(
        'departments.Department',
        on_delete=models.CASCADE,
        related_name='file_categories',
    )
    name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=90)
    color = models.CharField(max_length=20, choices=COLOR_CHOICES, default='primary')
    description = models.CharField(max_length=240, blank=True)

    class Meta:
        ordering = ['name']
        unique_together = ('department', 'slug')
        verbose_name = 'File Category'
        verbose_name_plural = 'File Categories'

    def __str__(self):
        return f"{self.department.code}: {self.name}"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class FileFolder(models.Model):
    department = models.ForeignKey(
        'departments.Department',
        on_delete=models.CASCADE,
        related_name='file_folders',
    )
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='children',
    )
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=120)
    description = models.CharField(max_length=240, blank=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']
        unique_together = ('department', 'parent', 'slug')
        verbose_name = 'File Folder'
        verbose_name_plural = 'File Folders'

    def __str__(self):
        return f"{self.department.code} / {self.full_path}"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def clean(self):
        if self.parent_id:
            if self.parent.department_id != self.department_id:
                raise ValidationError({'parent': 'Parent folder must belong to the same department.'})
            if self.pk and self.parent_id == self.pk:
                raise ValidationError({'parent': 'A folder cannot be its own parent.'})

    @property
    def full_path(self):
        parts = [self.name]
        node = self.parent
        visited = {self.pk}
        while node and node.pk not in visited:
            parts.append(node.name)
            visited.add(node.pk)
            node = node.parent
        return ' / '.join(reversed(parts))


def dept_file_upload_path(instance, filename):
    safe_name = os.path.basename(filename or 'file')
    folder_slug = instance.folder.slug if instance.folder_id and instance.folder else 'root'
    return f"departments/{instance.department.slug}/files/{folder_slug}/{safe_name}"


class StoredFile(models.Model):
    TYPE_CHOICES = [
        ('image', 'Image'),
        ('document', 'Document'),
        ('spreadsheet', 'Spreadsheet'),
        ('presentation', 'Presentation'),
        ('archive', 'Archive'),
        ('video', 'Video'),
        ('other', 'Other'),
    ]

    department = models.ForeignKey(
        'departments.Department',
        on_delete=models.CASCADE,
        related_name='stored_files',
    )
    folder = models.ForeignKey(
        FileFolder,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='files',
    )
    category = models.ForeignKey(
        FileCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='files',
    )
    title = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    file = models.FileField(upload_to=dept_file_upload_path)
    original_name = models.CharField(max_length=255, blank=True)
    file_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='other')
    mime_type = models.CharField(max_length=120, blank=True)
    file_size = models.PositiveBigIntegerField(default=0)
    alt_text = models.CharField(max_length=200, blank=True)
    is_public = models.BooleanField(
        default=True,
        help_text='Allow public portal visitors to view/download this file.',
    )
    download_count = models.PositiveIntegerField(default=0)
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Stored File'
        verbose_name_plural = 'Stored Files'

    def __str__(self):
        return f"{self.department.code}: {self.title}"

    def clean(self):
        if self.folder_id and self.folder.department_id != self.department_id:
            raise ValidationError({'folder': 'Folder must belong to the same department.'})
        if self.category_id and self.category.department_id != self.department_id:
            raise ValidationError({'category': 'Category must belong to the same department.'})

    @staticmethod
    def detect_type(filename):
        ext = os.path.splitext(filename)[1].lower()
        if ext in {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp'}:
            return 'image'
        if ext in {'.pdf', '.doc', '.docx', '.txt', '.md', '.rtf', '.odt'}:
            return 'document'
        if ext in {'.xls', '.xlsx', '.csv', '.ods'}:
            return 'spreadsheet'
        if ext in {'.ppt', '.pptx', '.odp'}:
            return 'presentation'
        if ext in {'.zip', '.rar', '.7z', '.tar', '.gz'}:
            return 'archive'
        if ext in {'.mp4', '.webm', '.mov', '.avi'}:
            return 'video'
        return 'other'

    def save(self, *args, **kwargs):
        if self.file:
            if not self.original_name:
                self.original_name = os.path.basename(self.file.name)
            try:
                self.file_size = self.file.size
            except Exception:
                pass
            self.file_type = self.detect_type(self.original_name or self.file.name)
        super().save(*args, **kwargs)

    @property
    def size_display(self):
        size = float(self.file_size or 0)
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}" if unit != 'B' else f"{int(size)} B"
            size /= 1024.0
        return f"{size:.1f} TB"

    @property
    def icon_class(self):
        return {
            'image': 'bi-file-earmark-image text-primary',
            'document': 'bi-file-earmark-text text-danger',
            'spreadsheet': 'bi-file-earmark-spreadsheet text-success',
            'presentation': 'bi-file-earmark-easel text-warning',
            'archive': 'bi-file-earmark-zip text-secondary',
            'video': 'bi-file-earmark-play text-info',
        }.get(self.file_type, 'bi-file-earmark text-muted')

    def get_public_url(self):
        return reverse('filestore:serve_file', kwargs={
            'dept_slug': self.department.slug,
            'file_id': self.id,
        })


from django.db.models.signals import post_delete
from django.dispatch import receiver


@receiver(post_delete, sender=StoredFile)
def _cleanup_stored_file_on_delete(sender, instance, **kwargs):
    """Removes the physical file on disk whenever a StoredFile is deleted (including dept cascade)."""
    if instance.file:
        try:
            instance.file.delete(save=False)
        except Exception:
            pass
