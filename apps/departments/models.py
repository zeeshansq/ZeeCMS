from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils.text import slugify


def dept_logo_path(instance, filename):
    return f"departments/{instance.slug}/branding/{filename}"


def dept_hero_path(instance, filename):
    return f"departments/{instance.slug}/hero/{filename}"


class Department(models.Model):
    HERO_STYLE_CHOICES = [
        ('gradient', 'Gradient Banner'),
        ('image', 'Background Image'),
        ('pattern', 'Geometric Pattern + Gradient'),
    ]

    HERO_GRADIENT_CHOICES = [
        ('linear-gradient(135deg, #0f172a 0%, #1e40af 55%, #0284c7 100%)', 'Oceanic Blue'),
        ('linear-gradient(135deg, #064e3b 0%, #047857 55%, #0d9488 100%)', 'Emerald Teal'),
        ('linear-gradient(135deg, #312e81 0%, #4338ca 55%, #7c3aed 100%)', 'Royal Indigo'),
        ('linear-gradient(135deg, #7c2d12 0%, #b45309 55%, #d97706 100%)', 'Amber Horizon'),
        ('linear-gradient(135deg, #1f2937 0%, #374151 55%, #4b5563 100%)', 'Executive Slate'),
        ('linear-gradient(135deg, #881337 0%, #be123c 55%, #e11d48 100%)', 'Crimson Pulse'),
    ]

    HERO_HEIGHT_CHOICES = [
        ('compact', 'Compact (160px)'),
        ('normal', 'Standard (220px)'),
        ('tall', 'Spacious (290px)'),
    ]

    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    code = models.CharField(max_length=16, unique=True, help_text='Short code, e.g. IT, HR, FIN')
    short_description = models.TextField(blank=True)
    icon = models.CharField(max_length=60, default='bi-building', help_text='Bootstrap icon class')
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    is_maintenance = models.BooleanField(default=False)

    # Branding & Theme
    primary_color = models.CharField(max_length=20, default='#1e40af')
    secondary_color = models.CharField(max_length=20, default='#0f172a')
    accent_color = models.CharField(max_length=20, default='#0284c7')
    logo = models.ImageField(upload_to=dept_logo_path, null=True, blank=True)

    # Hero Section
    hero_badge = models.CharField(max_length=60, blank=True, default='Department Portal')
    hero_title = models.CharField(max_length=160, blank=True)
    hero_subtitle = models.CharField(max_length=300, blank=True)
    hero_style = models.CharField(max_length=20, choices=HERO_STYLE_CHOICES, default='pattern')
    hero_gradient = models.CharField(
        max_length=160,
        choices=HERO_GRADIENT_CHOICES,
        default='linear-gradient(135deg, #0f172a 0%, #1e40af 55%, #0284c7 100%)',
    )
    hero_image = models.ImageField(upload_to=dept_hero_path, null=True, blank=True)
    hero_overlay_opacity = models.DecimalField(max_digits=3, decimal_places=2, default=0.55)
    hero_height = models.CharField(max_length=20, choices=HERO_HEIGHT_CHOICES, default='normal')
    hero_cta_text = models.CharField(max_length=60, blank=True)
    hero_cta_url = models.CharField(max_length=255, blank=True)

    # Layout & News Ticker
    show_left_menu = models.BooleanField(default=True)
    show_news_sidebar = models.BooleanField(default=True)
    left_menu_title = models.CharField(max_length=80, default='Quick Navigation')
    news_sidebar_title = models.CharField(max_length=80, default='Latest News')
    news_ticker_speed = models.PositiveIntegerField(
        default=28,
        help_text='Scroll duration in seconds (lower = faster)',
    )
    news_ticker_max_items = models.PositiveIntegerField(default=10)
    news_pause_on_hover = models.BooleanField(default=True)

    # Advanced / SEO
    default_page = models.ForeignKey(
        'pages.Page',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='+',
    )
    custom_css = models.TextField(blank=True)
    footer_note = models.CharField(max_length=220, blank=True)
    seo_title = models.CharField(max_length=160, blank=True)
    seo_description = models.CharField(max_length=300, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['order', 'name']
        verbose_name = 'Department'
        verbose_name_plural = 'Departments'

    def __str__(self):
        return f"{self.name} ({self.code})"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        if not self.hero_title:
            self.hero_title = self.name
        super().save(*args, **kwargs)

    def clean(self):
        if self.default_page_id and self.default_page.department_id != self.id:
            raise ValidationError({'default_page': 'Default page must belong to this same department.'})

    def get_absolute_url(self):
        return reverse('departments:portal_home', kwargs={'dept_slug': self.slug})

    @property
    def hero_height_px(self):
        return {'compact': '160px', 'normal': '220px', 'tall': '290px'}.get(self.hero_height, '220px')
