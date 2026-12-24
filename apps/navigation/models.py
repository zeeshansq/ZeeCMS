from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse


class BaseNavItem(models.Model):
    LINK_TYPES = [
        ('page', 'Internal Page'),
        ('file', 'Department File Store Link'),
        ('news', 'Department News Feed'),
        ('url', 'External / Custom URL'),
    ]

    department = models.ForeignKey(
        'departments.Department',
        on_delete=models.CASCADE,
        related_name='%(class)ss',
    )
    label = models.CharField(max_length=100)
    icon = models.CharField(max_length=60, blank=True, help_text='Bootstrap icon class, e.g. bi-file-text')
    link_type = models.CharField(max_length=16, choices=LINK_TYPES, default='page')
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
    open_in_new_tab = models.BooleanField(default=False)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        abstract = True
        ordering = ['order', 'id']

    def clean(self):
        if self.target_page_id and self.target_page.department_id != self.department_id:
            raise ValidationError({'target_page': 'Selected page must belong to this department.'})
        if self.target_file_id and self.target_file.department_id != self.department_id:
            raise ValidationError({'target_file': 'Selected file must belong to this department.'})

    def get_url(self):
        from apps.core.security import validate_safe_url
        if self.link_type == 'page' and self.target_page_id:
            return self.target_page.get_absolute_url()
        if self.link_type == 'file' and self.target_file_id:
            return self.target_file.get_public_url()
        if self.link_type == 'news':
            return reverse('departments:news_list', kwargs={'dept_slug': self.department.slug})
        return validate_safe_url(self.external_url, '#')


class DeptTopNavItem(BaseNavItem):
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='children',
    )

    class Meta(BaseNavItem.Meta):
        verbose_name = 'Department Top Nav Item'
        verbose_name_plural = 'Department Top Nav Items'

    def __str__(self):
        return f"{self.department.code} [Top]: {self.label}"

    def clean(self):
        super().clean()
        if self.parent_id:
            if self.parent.department_id != self.department_id:
                raise ValidationError({'parent': 'Parent nav item must belong to this department.'})
            if self.pk and self.parent_id == self.pk:
                raise ValidationError({'parent': 'Item cannot be its own parent.'})


class DeptLeftMenuItem(BaseNavItem):
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='children',
    )
    is_section_header = models.BooleanField(
        default=False,
        help_text='Display as a non-clickable section heading in the left menu.',
    )

    class Meta(BaseNavItem.Meta):
        verbose_name = 'Department Left Menu Item'
        verbose_name_plural = 'Department Left Menu Items'

    def __str__(self):
        return f"{self.department.code} [Left]: {self.label}"

    def clean(self):
        super().clean()
        if self.parent_id:
            if self.parent.department_id != self.department_id:
                raise ValidationError({'parent': 'Parent menu item must belong to this department.'})
            if self.pk and self.parent_id == self.pk:
                raise ValidationError({'parent': 'Item cannot be its own parent.'})
