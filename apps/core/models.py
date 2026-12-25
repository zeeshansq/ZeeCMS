from django.db import models


class OrgSettings(models.Model):
    HERO_STYLES = [
        ('gradient-navy', 'Midnight Navy Gradient'),
        ('gradient-emerald', 'Emerald Slate Gradient'),
        ('gradient-indigo', 'Royal Indigo Gradient'),
        ('image', 'Custom Hero Image'),
    ]

    ANNOUNCEMENT_STYLES = [
        ('warning', 'Amber Warning'),
        ('info', 'Cyan Info'),
        ('primary', 'Blue Notice'),
        ('success', 'Green Success'),
        ('danger', 'Red Urgent Alert'),
    ]

    GRID_COL_CHOICES = [
        (2, '2 Columns per Row'),
        (3, '3 Columns per Row'),
        (4, '4 Columns per Row'),
    ]

    # Identity & Branding
    org_name = models.CharField(max_length=160, default='Pakistan Nuclear Regulatory Authority (PNRA)')
    short_name = models.CharField(max_length=40, default='PNRA Portal')
    tagline = models.CharField(
        max_length=260,
        default='Unified multi-department knowledge & web portal platform',
    )
    logo = models.ImageField(upload_to='org/branding/', null=True, blank=True)

    # Theme Colors
    primary_color = models.CharField(max_length=20, default='#0f3a6d')
    accent_color = models.CharField(max_length=20, default='#0284c7')
    topbar_bg_color = models.CharField(max_length=20, default='#0f172a')
    footer_bg_color = models.CharField(max_length=20, default='#0f172a')

    # Hero Section
    hero_badge_text = models.CharField(max_length=100, default='Multi-Department Organization Portal')
    hero_title = models.CharField(max_length=180, default='Welcome to Our Organization Portal')
    hero_subtitle = models.TextField(
        default='Explore dedicated department portals, latest announcements, policies, and shared resources — all running securely offline.',
    )
    hero_style = models.CharField(max_length=30, choices=HERO_STYLES, default='gradient-navy')
    hero_image = models.ImageField(upload_to='org/hero/', null=True, blank=True)
    hero_cta_primary_text = models.CharField(max_length=60, default='Browse Directorates')
    hero_cta_primary_url = models.CharField(max_length=255, default='#departments')
    hero_cta_secondary_text = models.CharField(max_length=60, default='Directorate Studio')
    hero_cta_secondary_url = models.CharField(max_length=255, default='/accounts/login/')
    show_hero_stats = models.BooleanField(default=True)

    # Landing Page Sections
    departments_section_title = models.CharField(max_length=120, default='Department Web Portals')
    departments_section_subtitle = models.CharField(
        max_length=260,
        default='Each directorate manages its own isolated portal, pages, navigation menus, news ticker, and file store.',
    )
    departments_grid_cols = models.PositiveSmallIntegerField(choices=GRID_COL_CHOICES, default=3)
    show_org_news = models.BooleanField(default=True)
    org_news_max_items = models.PositiveSmallIntegerField(default=8)

    # Announcement Banner
    announcement_text = models.CharField(max_length=300, blank=True)
    announcement_active = models.BooleanField(default=False)
    announcement_style = models.CharField(max_length=20, choices=ANNOUNCEMENT_STYLES, default='warning')

    # Contact & Footer
    contact_email = models.CharField(max_length=160, blank=True, default='info@pnra.local')
    contact_phone = models.CharField(max_length=80, blank=True, default='+92-51-9263019')
    address = models.CharField(max_length=240, blank=True, default='PNRA Headquarters, Sector G-8/1, Islamabad')
    footer_text = models.CharField(
        max_length=260,
        default='© 2026 Pakistan Nuclear Regulatory Authority (PNRA) · Offline Local Intranet CMS',
    )
    custom_css = models.TextField(blank=True)

    # Visual Editor for Main Organization Landing Page
    home_use_custom = models.BooleanField(
        default=False,
        help_text='When enabled, renders the custom visual-editor layout on the main landing page.',
    )
    home_html = models.TextField(blank=True)
    home_css = models.TextField(blank=True)
    home_builder_json = models.JSONField(default=dict, blank=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Organization Settings'
        verbose_name_plural = 'Organization Settings'

    def __str__(self):
        return self.org_name

    @property
    def dept_col_class(self):
        return {2: 'col-md-6', 3: 'col-md-6 col-lg-4', 4: 'col-md-6 col-lg-3'}.get(
            self.departments_grid_cols, 'col-md-6 col-lg-4'
        )

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class CommonTopNavItem(models.Model):
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='children',
        help_text='Optional parent item to create dropdowns and multi-level submenus.',
    )
    label = models.CharField(max_length=80)
    url = models.CharField(max_length=255, default='#', help_text='Relative path (e.g. /), #, or full URL')
    icon = models.CharField(max_length=60, blank=True, help_text='Bootstrap icon class, e.g. bi-house')
    order = models.PositiveIntegerField(default=0)
    open_in_new_tab = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['order', 'id']
        verbose_name = 'Common Top Navbar Item'
        verbose_name_plural = 'Common Top Navbar Items'

    def __str__(self):
        return self.label

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.pk and self.parent_id == self.pk:
            raise ValidationError({'parent': 'An item cannot be its own parent.'})
        # Prevent ancestor cycles
        cur = self.parent
        seen = {self.pk} if self.pk else set()
        while cur is not None:
            if cur.pk in seen:
                raise ValidationError({'parent': 'Circular submenu hierarchy is not allowed.'})
            seen.add(cur.pk)
            cur = cur.parent
