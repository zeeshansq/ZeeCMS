import os
import re
from urllib.parse import urlparse
from PIL import Image
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils.text import slugify

HEX_COLOR_RE = re.compile(r'^#[0-9a-fA-F]{6}$')
IMAGE_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.gif', '.webp'}
DANGEROUS_CSS_RE = re.compile(
    r'(</\s*style|<\s*script|expression\s*\(|javascript\s*:|vbscript\s*:|@import|behavior\s*:|url\s*\(\s*["\']?\s*https?://)',
    re.IGNORECASE,
)


def validate_hex_color(value: str, fallback: str = '#0f3a6d') -> str:
    val = (value or '').strip()
    if HEX_COLOR_RE.match(val):
        return val.lower()
    return fallback


def validate_choice(value: str, choices, fallback: str) -> str:
    allowed = {k for k, _ in choices}
    return value if value in allowed else fallback


def sanitize_css(raw_css: str) -> str:
    """Strips tag breakouts, angle brackets, external url(), and legacy JS-in-CSS vectors."""
    if not raw_css:
        return ''
    cleaned = raw_css.replace('\x00', '').replace('<', '').replace('>', '')
    cleaned = DANGEROUS_CSS_RE.sub('/* blocked */', cleaned)
    return cleaned


def validate_safe_url(raw_url: str, fallback: str = '#') -> str:
    """Allows only safe relative URLs or http/https/mailto/tel schemes."""
    url = (raw_url or '').strip()
    if not url:
        return fallback
    if url.startswith(('#', '/')):
        if url.startswith('//'):
            return fallback
        return url
    parsed = urlparse(url)
    if parsed.scheme.lower() in ('http', 'https', 'mailto', 'tel'):
        return url
    return fallback


def _verify_image_content(uploaded_file):
    pos = uploaded_file.tell() if hasattr(uploaded_file, 'tell') else 0
    try:
        img = Image.open(uploaded_file)
        img.verify()
    except Exception:
        raise ValidationError('Uploaded image file is invalid or corrupted.')
    finally:
        if hasattr(uploaded_file, 'seek'):
            uploaded_file.seek(pos)


def validate_uploaded_file(uploaded_file):
    """Enforces extension allowlist, max upload size, and Pillow image verification."""
    if not uploaded_file:
        raise ValidationError('No file provided.')
    name = os.path.basename(uploaded_file.name or '')
    ext = os.path.splitext(name)[1].lower()
    allowed = getattr(settings, 'ALLOWED_UPLOAD_EXTENSIONS', set())
    if allowed and ext not in allowed:
        raise ValidationError(
            f'File type "{ext or "unknown"}" is not permitted. '
            f'Allowed types are configured in ALLOWED_UPLOAD_EXTENSIONS.'
        )
    max_bytes = getattr(settings, 'MAX_UPLOAD_BYTES', 50 * 1024 * 1024)
    if uploaded_file.size > max_bytes:
        raise ValidationError(f'File exceeds maximum allowed size of {settings.MAX_UPLOAD_MB} MB.')
    if ext in IMAGE_EXTENSIONS:
        _verify_image_content(uploaded_file)


def validate_image_upload(uploaded_file):
    """Strict validator specifically for branding logo & hero image uploads."""
    if not uploaded_file:
        raise ValidationError('No image provided.')
    name = os.path.basename(uploaded_file.name or '')
    ext = os.path.splitext(name)[1].lower()
    if ext not in IMAGE_EXTENSIONS:
        raise ValidationError(f'Only raster image files ({", ".join(sorted(IMAGE_EXTENSIONS))}) are allowed here.')
    max_bytes = getattr(settings, 'MAX_UPLOAD_BYTES', 50 * 1024 * 1024)
    if uploaded_file.size > max_bytes:
        raise ValidationError(f'Image exceeds maximum allowed size of {settings.MAX_UPLOAD_MB} MB.')
    _verify_image_content(uploaded_file)


def make_unique_slug(model_cls, base_text: str, extra_filter: dict | None = None, exclude_pk=None) -> str:
    base = slugify(base_text) or 'item'
    slug = base
    counter = 2
    qs = model_cls.objects.all()
    if extra_filter:
        qs = qs.filter(**extra_filter)
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    while qs.filter(slug=slug).exists():
        slug = f'{base}-{counter}'
        counter += 1
    return slug
