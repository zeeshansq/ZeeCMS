from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models


class UserProfile(models.Model):
    ROLE_ORG_ADMIN = 'org_admin'
    ROLE_DEPT_ADMIN = 'dept_admin'
    ROLE_DEPT_EDITOR = 'dept_editor'

    ROLE_CHOICES = [
        (ROLE_ORG_ADMIN, 'Organization Admin'),
        (ROLE_DEPT_ADMIN, 'Department Portal Admin'),
        (ROLE_DEPT_EDITOR, 'Department Content Editor'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_DEPT_EDITOR)
    department = models.ForeignKey(
        'departments.Department',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='members',
        help_text='Required for Department Admin/Editor. Leave blank for Organization Admin.',
    )
    job_title = models.CharField(max_length=120, blank=True)
    employee_id = models.CharField(max_length=40, blank=True)
    phone = models.CharField(max_length=40, blank=True)
    office_location = models.CharField(max_length=160, blank=True)
    bio = models.TextField(blank=True)
    avatar = models.ImageField(upload_to='users/avatars/', null=True, blank=True)

    class Meta:
        verbose_name = 'User Profile'
        verbose_name_plural = 'User Profiles'

    def __str__(self):
        dept = f" ({self.department.code})" if self.department else " (All Org)"
        return f"{self.user.username} - {self.get_role_display()}{dept}"

    @property
    def display_name(self):
        full = self.user.get_full_name().strip()
        return full or self.user.username

    @property
    def initials(self):
        name = self.display_name
        parts = [p for p in name.split() if p]
        if len(parts) >= 2:
            return (parts[0][0] + parts[-1][0]).upper()
        return name[:2].upper()

    def clean(self):
        if self.role != self.ROLE_ORG_ADMIN and not self.department_id:
            raise ValidationError('Department Admin and Editor accounts must be assigned to a department.')

    @property
    def is_org_admin(self):
        return self.user.is_superuser or self.role == self.ROLE_ORG_ADMIN

    @property
    def is_dept_admin(self):
        return self.is_org_admin or self.role == self.ROLE_DEPT_ADMIN

    def can_manage_department(self, department):
        if self.user.is_superuser or self.role == self.ROLE_ORG_ADMIN:
            return True
        if department is None:
            return False
        return self.department_id == department.id
