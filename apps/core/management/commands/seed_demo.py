import io
from datetime import timedelta
from PIL import Image, ImageDraw
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.accounts.models import UserProfile
from apps.core.models import CommonTopNavItem, OrgSettings
from apps.departments.models import Department
from apps.filestore.models import FileCategory, FileFolder, StoredFile
from apps.navigation.models import DeptLeftMenuItem, DeptTopNavItem
from apps.news.models import NewsItem
from apps.pages.models import Page, PageRevision, ReusableSection


def make_banner_png(title: str, subtitle='Pakistan Nuclear Regulatory Authority', size=(920, 300), bg_rgb=(15, 58, 109), accent_rgb=(2, 132, 199)):
    w, h = size
    img = Image.new('RGB', size, color=bg_rgb)
    draw = ImageDraw.Draw(img)
    for x in range(-h, w + h, 46):
        draw.line([(x, 0), (x + h // 2, h)], fill=accent_rgb, width=2)
    draw.rectangle([20, 20, w - 20, h - 20], outline=(255, 255, 255), width=3)
    draw.text((48, h // 2 - 22), title, fill=(255, 255, 255))
    draw.text((48, h // 2 + 12), subtitle, fill=(219, 234, 254))
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return ContentFile(buf.getvalue())


class Command(BaseCommand):
    help = 'Seeds Pakistan Nuclear Regulatory Authority (PNRA) departments, pages, file stores, menus, and news.'

    def handle(self, *args, **options):
        self.stdout.write('Seeding Pakistan Nuclear Regulatory Authority (PNRA) portal data…')

        # Clean out previous generic demo departments/users so portal is purely PNRA
        Department.objects.filter(slug__in=['it', 'hr', 'finance']).delete()
        User.objects.filter(username__in=['it_admin', 'hr_admin', 'fin_editor']).delete()

        # 1. Organization Settings
        org = OrgSettings.get_solo()
        org.org_name = 'Pakistan Nuclear Regulatory Authority (PNRA)'
        org.short_name = 'PNRA Portal'
        org.tagline = 'Regulating nuclear safety, radiation protection, and security across Pakistan'
        org.hero_title = 'Pakistan Nuclear Regulatory Authority'
        org.hero_subtitle = (
            'Unified intranet web portal connecting PNRA directorates with dedicated portals, '
            'organigrams, job descriptions, work plans, annual reports, feedback channels, and isolated file stores.'
        )
        org.hero_style = 'gradient-emerald'
        org.announcement_active = True
        org.announcement_text = (
            'PNRA Intranet Portal: Sign in with admin, nsd_admin, rpd_admin, hrtd_admin, or itsd_editor '
            'to explore isolated directorate management studios.'
        )
        org.footer_text = '© 2026 Pakistan Nuclear Regulatory Authority (PNRA) · Offline Local Intranet CMS'
        org.save()

        # 2. Common Top Navbar (Admin-managed)
        CommonTopNavItem.objects.all().delete()
        for label, url, icon, order in [
            ('PNRA Home', '/', 'bi-house-door', 1),
            ('Nuclear Safety (NSD)', '/dept/nsd/', 'bi-shield-check', 2),
            ('Radiation Protection (RPD)', '/dept/rpd/', 'bi-radioactive', 3),
            ('HR & Training (HRTD)', '/dept/hrtd/', 'bi-people', 4),
            ('IT & Security (ITSD)', '/dept/itsd/', 'bi-cpu', 5),
        ]:
            CommonTopNavItem.objects.create(label=label, url=url, icon=icon, order=order)

        # 3. Directorates Configuration
        dept_specs = [
            {
                'slug': 'nsd',
                'name': 'Nuclear Safety Directorate',
                'code': 'NSD',
                'short_description': 'Safety reviews, licensing oversight, inspection programs, and regulatory standards for nuclear installations.',
                'icon': 'bi-shield-check',
                'order': 1,
                'primary_color': '#0f3a6d',
                'secondary_color': '#0b2545',
                'accent_color': '#0284c7',
                'hero_badge': 'PNRA Directorate · Regulatory Oversight',
                'hero_title': 'Nuclear Safety Directorate (NSD)',
                'hero_subtitle': 'Ensuring safe siting, design, construction, commissioning, and operation of nuclear installations.',
                'hero_style': 'pattern',
                'hero_gradient': 'linear-gradient(135deg, #0b2545 0%, #0f3a6d 55%, #0284c7 100%)',
                'hero_height': 'normal',
                'hero_cta_text': 'Safety & Licensing',
                'hero_cta_url': '/dept/nsd/p/safety-licensing/',
                'left_menu_title': 'NSD Navigation',
                'news_sidebar_title': 'NSD Updates',
                'footer_note': 'NSD Office · PNRA HQ, Islamabad · Ext. 2101',
                'color_rgb': (15, 58, 109),
                'accent_rgb': (2, 132, 199),
                'username': 'nsd_admin',
                'role': UserProfile.ROLE_DEPT_ADMIN,
                'lead': 'Engr. Kamran Ahmed',
                'lead_role': 'Director General (NSD)',
                'ext': '2101',
                'extra_slug': 'safety-licensing',
                'extra_title': 'Safety Reviews & Licensing',
                'extra_summary': 'Licensing stages, safety analysis report (SAR) review workflow & inspection benchmarks.',
                'extra_icon': 'bi-clipboard2-check',
            },
            {
                'slug': 'rpd',
                'name': 'Radiation Protection Directorate',
                'code': 'RPD',
                'short_description': 'Licensing and monitoring of radiation facilities in medicine, industry, agriculture, and research.',
                'icon': 'bi-brightness-high',
                'order': 2,
                'primary_color': '#047857',
                'secondary_color': '#064e3b',
                'accent_color': '#0d9488',
                'hero_badge': 'PNRA Directorate · Radiation Safety',
                'hero_title': 'Radiation Protection Directorate (RPD)',
                'hero_subtitle': 'Protecting workers, patients, the public, and the environment from harmful ionizing radiation.',
                'hero_style': 'gradient',
                'hero_gradient': 'linear-gradient(135deg, #064e3b 0%, #047857 55%, #0d9488 100%)',
                'hero_height': 'tall',
                'hero_cta_text': 'Dosimetry & Permits',
                'hero_cta_url': '/dept/rpd/p/dosimetry-permits/',
                'left_menu_title': 'RPD Navigation',
                'news_sidebar_title': 'RPD Alerts',
                'footer_note': 'RPD Office · PNRA HQ, Islamabad · Ext. 2201',
                'color_rgb': (4, 120, 87),
                'accent_rgb': (13, 148, 136),
                'username': 'rpd_admin',
                'role': UserProfile.ROLE_DEPT_ADMIN,
                'lead': 'Dr. Ayesha Siddiqui',
                'lead_role': 'Director (RPD)',
                'ext': '2201',
                'extra_slug': 'dosimetry-permits',
                'extra_title': 'Radiation Dosimetry & Permits',
                'extra_summary': 'Permit procedures for medical, industrial & research radiation sources and dosimetry FAQs.',
                'extra_icon': 'bi-shield-plus',
            },
            {
                'slug': 'hrtd',
                'name': 'HR & Training Directorate',
                'code': 'HRTD',
                'short_description': 'Recruitment, personnel development, regulatory training programs, fellowships, and employee services.',
                'icon': 'bi-people-fill',
                'order': 3,
                'primary_color': '#4338ca',
                'secondary_color': '#1e1b4b',
                'accent_color': '#7c3aed',
                'hero_badge': 'PNRA Directorate · Capacity Building',
                'hero_title': 'Human Resources & Training Directorate (HRTD)',
                'hero_subtitle': 'Building competent regulatory professionals through structured training, ethics, and career growth.',
                'hero_style': 'pattern',
                'hero_gradient': 'linear-gradient(135deg, #1e1b4b 0%, #4338ca 55%, #7c3aed 100%)',
                'hero_height': 'normal',
                'hero_cta_text': 'Training Calendar',
                'hero_cta_url': '/dept/hrtd/p/training-calendar/',
                'left_menu_title': 'HRTD Menu',
                'news_sidebar_title': 'HRTD Circulars',
                'footer_note': 'HRTD Office · PNRA HQ, Islamabad · Ext. 2301',
                'color_rgb': (67, 56, 202),
                'accent_rgb': (124, 58, 237),
                'username': 'hrtd_admin',
                'role': UserProfile.ROLE_DEPT_ADMIN,
                'lead': 'Mrs. Nadia Farooq',
                'lead_role': 'Director (HRTD)',
                'ext': '2301',
                'extra_slug': 'training-calendar',
                'extra_title': 'Training Calendar & Fellowships',
                'extra_summary': '2026 regulatory workshops, NISAS induction courses, and staff development schedule.',
                'extra_icon': 'bi-mortarboard',
            },
            {
                'slug': 'itsd',
                'name': 'IT & Security Directorate',
                'code': 'ITSD',
                'short_description': 'Enterprise intranet portals, information security, regulatory databases, and technical helpdesk services.',
                'icon': 'bi-cpu',
                'order': 4,
                'primary_color': '#1e293b',
                'secondary_color': '#0f172a',
                'accent_color': '#2563eb',
                'hero_badge': 'PNRA Directorate · Digital Services',
                'hero_title': 'IT & Security Directorate (ITSD)',
                'hero_subtitle': 'Reliable offline-first intranet platforms, cybersecurity controls, and digital support across PNRA.',
                'hero_style': 'pattern',
                'hero_gradient': 'linear-gradient(135deg, #0f172a 0%, #1e293b 55%, #2563eb 100%)',
                'hero_height': 'compact',
                'hero_cta_text': 'Cyber & E-Services',
                'hero_cta_url': '/dept/itsd/p/cyber-eservices/',
                'left_menu_title': 'ITSD Menu',
                'news_sidebar_title': 'ITSD Notices',
                'footer_note': 'ITSD Helpdesk · PNRA HQ, Islamabad · Ext. 2401',
                'color_rgb': (30, 41, 59),
                'accent_rgb': (37, 99, 235),
                'username': 'itsd_editor',
                'role': UserProfile.ROLE_DEPT_EDITOR,
                'lead': 'Mr. Usman Tariq',
                'lead_role': 'Chief Information Officer',
                'ext': '2401',
                'extra_slug': 'cyber-eservices',
                'extra_title': 'Cybersecurity & E-Services',
                'extra_summary': 'Internal e-services catalog, information security rules, and system status metrics.',
                'extra_icon': 'bi-lock',
            },
        ]

        # Org Admin account
        def ensure_user(username, password, role, dept=None, superuser=False, title=''):
            user, _ = User.objects.get_or_create(
                username=username,
                defaults={'email': f'{username}@pnra.local', 'is_staff': superuser, 'is_superuser': superuser},
            )
            user.set_password(password)
            user.is_staff = superuser
            user.is_superuser = superuser
            user.save()
            UserProfile.objects.update_or_create(
                user=user,
                defaults={'role': role, 'department': dept, 'job_title': title},
            )
            return user

        ensure_user('admin', 'Admin@123', UserProfile.ROLE_ORG_ADMIN, None, True, 'PNRA Portal Administrator')

        def ensure_file(dept, user, title, filename, content_file, folder=None, category=None, is_public=True, desc='', alt=''):
            sf, created = StoredFile.objects.get_or_create(
                department=dept,
                title=title,
                defaults={
                    'folder': folder,
                    'category': category,
                    'description': desc,
                    'alt_text': alt or title,
                    'is_public': is_public,
                    'uploaded_by': user,
                    'original_name': filename,
                },
            )
            if created or not sf.file:
                sf.file.save(filename, content_file)
            return sf

        def upsert_page(dept, user, slug, title, summary, html, status='published', is_home=False):
            pg, _ = Page.objects.update_or_create(
                department=dept,
                slug=slug,
                defaults=dict(
                    title=title,
                    summary=summary,
                    status=status,
                    is_homepage=is_home,
                    html_content=html.strip(),
                    builder_json={},
                    created_by=user,
                    updated_by=user,
                ),
            )
            PageRevision.objects.get_or_create(
                page=pg,
                version_number=1,
                defaults={'title': pg.title, 'html_content': pg.html_content, 'note': 'Initial PNRA seeded version', 'saved_by': user},
            )
            return pg

        today = timezone.now().date()

        for spec in dept_specs:
            dept, _ = Department.objects.update_or_create(
                slug=spec['slug'],
                defaults={
                    k: spec[k]
                    for k in [
                        'name', 'code', 'short_description', 'icon', 'order',
                        'primary_color', 'secondary_color', 'accent_color',
                        'hero_badge', 'hero_title', 'hero_subtitle', 'hero_style',
                        'hero_gradient', 'hero_height', 'hero_cta_text', 'hero_cta_url',
                        'left_menu_title', 'news_sidebar_title', 'footer_note',
                    ]
                } | {'news_ticker_speed': 26, 'news_ticker_max_items': 12},
            )

            user = ensure_user(spec['username'], 'Dept@123', spec['role'], dept, False, spec['lead_role'])

            # Isolated File Store
            cat_pol, _ = FileCategory.objects.get_or_create(department=dept, slug='regulations-policies', defaults={'name': 'Regulations & Policies', 'color': 'primary'})
            cat_rpt, _ = FileCategory.objects.get_or_create(department=dept, slug='annual-reports', defaults={'name': 'Annual Reports', 'color': 'warning'})
            cat_frm, _ = FileCategory.objects.get_or_create(department=dept, slug='forms-jds', defaults={'name': 'Forms & JDs', 'color': 'success'})
            cat_med, _ = FileCategory.objects.get_or_create(department=dept, slug='media', defaults={'name': 'Media', 'color': 'info'})

            f_rpt, _ = FileFolder.objects.get_or_create(department=dept, parent=None, slug='annual-reports', defaults={'name': 'Annual Reports', 'description': 'Yearly directorate performance reports', 'created_by': user})
            f_wp, _ = FileFolder.objects.get_or_create(department=dept, parent=None, slug='work-plans', defaults={'name': 'Work Plans', 'description': 'Annual operational plans', 'created_by': user})
            f_jd, _ = FileFolder.objects.get_or_create(department=dept, parent=None, slug='job-descriptions', defaults={'name': 'Job Descriptions', 'description': 'Approved role descriptions', 'created_by': user})
            f_med, _ = FileFolder.objects.get_or_create(department=dept, parent=None, slug='media-gallery', defaults={'name': 'Media & Gallery', 'description': 'Official banners & avatars', 'created_by': user})

            report_2025 = ensure_file(
                dept, user, f"{spec['code']} Annual Report 2025", f"{spec['slug']}-annual-report-2025.txt",
                ContentFile(f"Pakistan Nuclear Regulatory Authority (PNRA)\n{spec['name']} — Annual Report 2025\n\nKey achievements, metrics, and regulatory milestones.\n".encode('utf-8')),
                folder=f_rpt, category=cat_rpt, desc=f"Annual performance report 2025 for {spec['name']}.",
            )
            report_2024 = ensure_file(
                dept, user, f"{spec['code']} Annual Report 2024", f"{spec['slug']}-annual-report-2024.txt",
                ContentFile(f"Pakistan Nuclear Regulatory Authority (PNRA)\n{spec['name']} — Annual Report 2024\n".encode('utf-8')),
                folder=f_rpt, category=cat_rpt, desc=f"Annual performance report 2024 for {spec['name']}.",
            )
            workplan_file = ensure_file(
                dept, user, f"{spec['code']} Annual Work Plan 2026", f"{spec['slug']}-workplan-2026.csv",
                ContentFile(f"Quarter,Initiative,Lead,Status\nQ1,Policy Review,{spec['code']} Lead,Completed\nQ2,Compliance Inspections,{spec['code']} Ops,In Progress\nQ3,Capacity Building,Training Team,Scheduled\nQ4,Annual Evaluation,DG Office,Planned\n".encode('utf-8')),
                folder=f_wp, category=cat_pol, desc=f"2026 Work Plan matrix for {spec['name']}.",
            )
            jd_file = ensure_file(
                dept, user, f"{spec['code']} Approved Job Descriptions", f"{spec['slug']}-job-descriptions.txt",
                ContentFile(f"PNRA — {spec['name']} Approved Job Descriptions (2026)\nIncludes Director, Deputy Director, Principal Engineer/Officer, and Support roles.\n".encode('utf-8')),
                folder=f_jd, category=cat_frm, desc='Official role specifications & duties.',
            )
            ensure_file(
                dept, user, f"{spec['code']} Restricted Internal Review (Private)", f"{spec['slug']}-internal-review.txt",
                ContentFile(f"CONFIDENTIAL — {spec['code']} ONLY\nNot accessible by other PNRA directorates or public visitors.\n".encode('utf-8')),
                folder=f_wp, category=cat_pol, is_public=False, desc='Restricted internal review document.',
            )
            banner_img = ensure_file(
                dept, user, f"{spec['code']} Official Banner", f"{spec['slug']}-banner.png",
                make_banner_png(f"{spec['name']} ({spec['code']})", 'Pakistan Nuclear Regulatory Authority · Intranet Portal', (920, 290), spec['color_rgb'], spec['accent_rgb']),
                folder=f_med, category=cat_med, desc='Directorate portal banner.',
            )
            av_img = ensure_file(
                dept, user, f"{spec['code']} Head Avatar", f"{spec['slug']}-avatar-head.png",
                make_banner_png(spec['code'], spec['lead_role'], (240, 240), spec['color_rgb'], spec['accent_rgb']),
                folder=f_med, category=cat_med, desc='Directorate head portrait placeholder.',
            )
            g1_img = ensure_file(
                dept, user, f"{spec['code']} Briefing Session", f"{spec['slug']}-gallery-1.png",
                make_banner_png(f"{spec['code']} Briefing Room", 'PNRA HQ Islamabad', (520, 320), spec['color_rgb'], spec['accent_rgb']),
                folder=f_med, category=cat_med, desc='Briefing room visual.',
            )
            g2_img = ensure_file(
                dept, user, f"{spec['code']} Technical Review", f"{spec['slug']}-gallery-2.png",
                make_banner_png(f"{spec['code']} Review Lab", 'Regulatory Excellence', (520, 320), spec['accent_rgb'], spec['color_rgb']),
                folder=f_med, category=cat_med, desc='Technical review visual.',
            )

            # ---- REQUIRED PAGE 1: INTRODUCTION (Homepage) ----
            intro_html = f"""
<div class="mb-4">
  <img src="{banner_img.get_public_url()}" alt="{spec['name']} Banner" class="img-fluid rounded-3 shadow-sm mb-3 w-100">
  <div class="border-bottom pb-2 mb-3">
    <h2 class="fw-bold mb-1">Introduction — {spec['name']}</h2>
    <p class="text-muted mb-0">{spec['short_description']}</p>
  </div>
  <div class="d-flex flex-wrap gap-2 mb-3">
    <a href="/dept/{dept.slug}/p/organigram/" class="btn btn-outline-primary btn-sm"><i class="bi bi-diagram-3 me-1"></i>Organigram</a>
    <a href="/dept/{dept.slug}/p/job-descriptions/" class="btn btn-outline-secondary btn-sm"><i class="bi bi-person-lines-fill me-1"></i>Job Descriptions</a>
    <a href="/dept/{dept.slug}/p/work-plans/" class="btn btn-outline-success btn-sm"><i class="bi bi-calendar-check me-1"></i>Work Plans</a>
    <a href="/dept/{dept.slug}/p/annual-reports/" class="btn btn-outline-warning btn-sm text-dark"><i class="bi bi-journal-text me-1"></i>Annual Reports</a>
    <a href="/dept/{dept.slug}/p/feedback/" class="btn btn-outline-info btn-sm text-dark"><i class="bi bi-chat-square-text me-1"></i>Feedback</a>
    <a href="/dept/{dept.slug}/p/{spec['extra_slug']}/" class="btn btn-primary btn-sm"><i class="bi {spec['extra_icon']} me-1"></i>{spec['extra_title']}</a>
  </div>
</div>
<div class="alert alert-info border-start border-4 border-info my-3">
  <strong><i class="bi bi-shield-check me-1"></i>PNRA Mandate:</strong> Operating under the Pakistan Nuclear Regulatory Authority Ordinance to ensure nuclear safety, radiation protection, and regulatory compliance across Pakistan.
</div>
<div class="row g-3 my-3">
  <div class="col-md-4"><div class="card border-0 bg-light h-100"><div class="card-body"><h5 class="fw-bold text-primary">Core Mandate</h5><p class="small text-muted mb-0">Independent regulatory oversight, technical assessments, and enforcement of safety standards.</p></div></div></div>
  <div class="col-md-4"><div class="card border-0 bg-light h-100"><div class="card-body"><h5 class="fw-bold text-success">Transparency</h5><p class="small text-muted mb-0">Published work plans, annual reports, and accessible guidance documents in our File Store.</p></div></div></div>
  <div class="col-md-4"><div class="card border-0 bg-light h-100"><div class="card-body"><h5 class="fw-bold text-dark">Coordination</h5><p class="small text-muted mb-0">Structured feedback and collaboration across PNRA headquarters and regional directorates.</p></div></div></div>
</div>
<div class="card border shadow-sm rounded-3 my-3">
  <div class="card-body d-flex flex-column flex-sm-row align-items-sm-center gap-3">
    <img src="{av_img.get_public_url()}" alt="{spec['lead']}" class="rounded-circle border flex-shrink-0" style="width:72px;height:72px;object-fit:cover;">
    <div class="flex-fill">
      <h5 class="fw-bold mb-0">{spec['lead']}</h5>
      <div class="small text-primary mb-1">{spec['lead_role']} · {spec['code']}</div>
      <div class="small text-muted"><i class="bi bi-envelope me-1"></i>{dept.slug}@pnra.local &nbsp;·&nbsp; <i class="bi bi-telephone me-1"></i>Ext. {spec['ext']} &nbsp;·&nbsp; PNRA HQ, Islamabad</div>
    </div>
  </div>
</div>
"""

            # ---- REQUIRED PAGE 2: ORGANIGRAM ----
            organigram_html = f"""
<div class="border-bottom pb-2 mb-3">
  <h2 class="fw-bold mb-1">Organigram — {spec['code']}</h2>
  <p class="text-muted mb-0">Reporting hierarchy and functional units within {spec['name']}.</p>
</div>
<div class="text-center my-4">
  <div class="d-inline-block px-4 py-3 rounded-3 text-white shadow-sm" style="background:{spec['primary_color']};min-width:260px;">
    <div class="small text-white-50 text-uppercase">Chairman / DG Oversight</div>
    <div class="fw-bold fs-5">{spec['lead']}</div>
    <div class="small">{spec['lead_role']}</div>
  </div>
  <div class="my-2 text-muted"><i class="bi bi-arrow-down fs-4"></i></div>
  <div class="row g-3 justify-content-center">
    <div class="col-md-4">
      <div class="border rounded-3 p-3 bg-light h-100 border-top border-4 border-primary">
        <span class="badge bg-primary mb-1">Unit A</span>
        <div class="fw-bold">Deputy Director (Operations)</div>
        <div class="small text-muted mt-1">Core regulatory execution, reviews, and inspections</div>
      </div>
    </div>
    <div class="col-md-4">
      <div class="border rounded-3 p-3 bg-light h-100 border-top border-4 border-success">
        <span class="badge bg-success mb-1">Unit B</span>
        <div class="fw-bold">Deputy Director (Policy &amp; Planning)</div>
        <div class="small text-muted mt-1">Standards, annual work plans, and reporting</div>
      </div>
    </div>
    <div class="col-md-4">
      <div class="border rounded-3 p-3 bg-light h-100 border-top border-4 border-secondary">
        <span class="badge bg-secondary mb-1">Unit C</span>
        <div class="fw-bold">Deputy Director (Coordination)</div>
        <div class="small text-muted mt-1">Documentation, feedback, and stakeholder liaison</div>
      </div>
    </div>
  </div>
</div>
<h4 class="fw-bold mt-4 mb-2">Section Strength Summary</h4>
<div class="table-responsive">
  <table class="table table-bordered table-striped align-middle">
    <thead class="table-dark"><tr><th>Unit</th><th>Section Head</th><th>Core Focus</th><th>Reporting Line</th></tr></thead>
    <tbody>
      <tr><td>Operations</td><td>Deputy Director (Ops)</td><td>Daily technical &amp; regulatory reviews</td><td>{spec['lead_role']}</td></tr>
      <tr><td>Policy &amp; Planning</td><td>Deputy Director (P&amp;P)</td><td>Work plans, guidelines &amp; annual reports</td><td>{spec['lead_role']}</td></tr>
      <tr><td>Coordination &amp; Support</td><td>Deputy Director (Coord)</td><td>Records, feedback &amp; cross-directorate support</td><td>{spec['lead_role']}</td></tr>
    </tbody>
  </table>
</div>
"""

            # ---- REQUIRED PAGE 3: JOB DESCRIPTIONS ----
            jd_html = f"""
<div class="border rounded-3 p-4 bg-light my-2">
  <div class="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-2">
    <div><span class="badge bg-success mb-1">Approved Charter</span><h3 class="fw-bold mb-0">{spec['code']} Job Descriptions &amp; Role Specifications</h3></div>
    <a href="{jd_file.get_public_url()}?download=1" class="btn btn-sm btn-primary"><i class="bi bi-download me-1"></i>Download JDs</a>
  </div>
  <p class="small text-muted mb-0">Standardized duties, qualifications, and reporting lines for authorized positions in {spec['name']}.</p>
</div>
<div class="table-responsive my-4">
  <table class="table table-striped table-bordered table-hover align-middle">
    <thead class="table-dark">
      <tr><th>Designation</th><th>Unit</th><th>Key Responsibilities</th><th>Qualification</th><th>Reports To</th></tr>
    </thead>
    <tbody>
      <tr>
        <td class="fw-semibold">{spec['lead_role']}</td>
        <td>Directorate HQ</td>
        <td>Overall leadership, policy approvals, strategic oversight &amp; annual reporting</td>
        <td>MSc / PhD + 15 yrs exp.</td>
        <td>Member / Chairman PNRA</td>
      </tr>
      <tr>
        <td class="fw-semibold">Deputy Director (Operations)</td>
        <td>Operations</td>
        <td>Manage technical assessments, inspections, and compliance verification</td>
        <td>MSc / BSc Engg + 10 yrs exp.</td>
        <td>{spec['lead_role']}</td>
      </tr>
      <tr>
        <td class="fw-semibold">Principal Officer / Engineer</td>
        <td>Policy &amp; Planning</td>
        <td>Draft regulations, compile quarterly work plans &amp; annual report inputs</td>
        <td>BSc / MSc + 6 yrs exp.</td>
        <td>Deputy Director (P&amp;P)</td>
      </tr>
      <tr>
        <td class="fw-semibold">Coordination &amp; Portal Officer</td>
        <td>Coordination</td>
        <td>Maintain directorate records, feedback tracker &amp; File Store documents</td>
        <td>Bachelor's / Master's + 3 yrs</td>
        <td>Deputy Director (Coord)</td>
      </tr>
    </tbody>
  </table>
</div>
<div class="alert alert-warning border-start border-4 border-warning">
  <strong>Note:</strong> Official signed job description updates are published in the <a href="/dept/{dept.slug}/files/" class="alert-link">{spec['code']} File Store</a> under the <strong>Forms &amp; JDs</strong> category.
</div>
"""

            # ---- REQUIRED PAGE 4: WORK PLANS ----
            workplans_html = f"""
<div class="row g-3 my-2 text-center">
  <div class="col-md-4"><div class="p-3 border rounded-3 bg-light"><div class="fs-2 fw-bold text-primary">12</div><div class="small text-muted">Annual Deliverables</div></div></div>
  <div class="col-md-4"><div class="p-3 border rounded-3 bg-light"><div class="fs-2 fw-bold text-success">78%</div><div class="small text-muted">YTD Completion</div></div></div>
  <div class="col-md-4"><div class="p-3 border rounded-3 bg-light"><div class="fs-2 fw-bold text-dark">2026</div><div class="small text-muted">Active Plan Cycle</div></div></div>
</div>
<h4 class="fw-bold mt-4 mb-3">2026 Work Plan Progress</h4>
<div class="vstack gap-3 my-2">
  <div>
    <div class="d-flex justify-content-between small fw-semibold mb-1"><span>Q1 — Baseline Policy &amp; Regulatory Review</span><span>100%</span></div>
    <div class="progress" style="height: 14px;"><div class="progress-bar bg-success" role="progressbar" style="width: 100%;">100%</div></div>
  </div>
  <div>
    <div class="d-flex justify-content-between small fw-semibold mb-1"><span>Q2–Q3 — Operational Execution &amp; Inspections</span><span>72%</span></div>
    <div class="progress" style="height: 14px;"><div class="progress-bar bg-primary progress-bar-striped" role="progressbar" style="width: 72%;">72%</div></div>
  </div>
  <div>
    <div class="d-flex justify-content-between small fw-semibold mb-1"><span>Q4 — Self-Assessment &amp; Annual Reporting</span><span>30%</span></div>
    <div class="progress" style="height: 14px;"><div class="progress-bar bg-warning text-dark progress-bar-striped progress-bar-animated" role="progressbar" style="width: 30%;">30%</div></div>
  </div>
</div>
<h4 class="fw-bold mt-4 mb-2">Quarterly Milestones Timeline</h4>
<div class="border-start border-3 border-primary ps-3 my-3 vstack gap-3">
  <div><span class="badge bg-success mb-1">Completed · Q1 2026</span><div class="fw-bold">Annual Work Plan Approval</div><div class="small text-muted">Targets endorsed and distributed to all sections.</div></div>
  <div><span class="badge bg-primary mb-1">In Progress · Q2–Q3 2026</span><div class="fw-bold">Mid-Year Regulatory Deliverables</div><div class="small text-muted">Execution of planned technical reviews, trainings &amp; audits.</div></div>
  <div><span class="badge bg-info text-dark mb-1">Planned · Q4 2026</span><div class="fw-bold">Performance Review &amp; 2027 Plan</div><div class="small text-muted">Consolidate KPI outcomes for the annual report.</div></div>
</div>
<div class="mt-3">
  <a href="{workplan_file.get_public_url()}?download=1" class="btn btn-primary btn-sm"><i class="bi bi-file-earmark-spreadsheet me-1"></i>Download 2026 Work Plan CSV</a>
</div>
"""

            # ---- REQUIRED PAGE 5: ANNUAL REPORTS ----
            reports_html = f"""
<div class="border-bottom pb-2 mb-3">
  <h2 class="fw-bold mb-1">Annual Reports — {spec['code']}</h2>
  <p class="text-muted mb-0">Official annual performance, compliance, and regulatory activity reports from {spec['name']}.</p>
</div>
<div class="border rounded-3 p-4 bg-light my-3">
  <div class="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-2">
    <div><span class="badge bg-warning text-dark mb-1">Latest Edition</span><h4 class="fw-bold mb-0">{spec['code']} Annual Report 2025</h4></div>
    <a href="{report_2025.get_public_url()}?download=1" class="btn btn-sm btn-primary"><i class="bi bi-download me-1"></i>Download 2025 Report</a>
  </div>
  <p class="small text-muted mb-2">Covers regulatory achievements, resource utilization, inspection outcomes, and future roadmap priorities.</p>
  <div class="small text-secondary border-top pt-2 d-flex flex-wrap gap-3">
    <span><strong>Ref:</strong> PNRA-{spec['code']}-AR-2025</span>
    <span><strong>Status:</strong> Published</span>
    <span><strong>Classification:</strong> Public / Intranet</span>
  </div>
</div>
<div class="border rounded-3 p-4 bg-white my-3">
  <div class="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-2">
    <div><span class="badge bg-secondary mb-1">Archive</span><h4 class="fw-bold mb-0">{spec['code']} Annual Report 2024</h4></div>
    <a href="{report_2024.get_public_url()}?download=1" class="btn btn-sm btn-outline-primary"><i class="bi bi-download me-1"></i>Download 2024 Report</a>
  </div>
  <p class="small text-muted mb-0">Previous year baseline report archived inside the {spec['code']} File Store.</p>
</div>
<h4 class="fw-bold mt-4 mb-2">Report Archive Summary</h4>
<div class="table-responsive">
  <table class="table table-bordered table-sm align-middle">
    <thead class="table-light"><tr><th>Year</th><th>Document Code</th><th>Prepared By</th><th>Action</th></tr></thead>
    <tbody>
      <tr><td>2025</td><td>PNRA-{spec['code']}-AR-2025</td><td>Policy &amp; Planning Unit</td><td><a href="{report_2025.get_public_url()}?download=1" class="btn btn-sm btn-outline-success">Download</a></td></tr>
      <tr><td>2024</td><td>PNRA-{spec['code']}-AR-2024</td><td>Policy &amp; Planning Unit</td><td><a href="{report_2024.get_public_url()}?download=1" class="btn btn-sm btn-outline-secondary">Download</a></td></tr>
    </tbody>
  </table>
</div>
"""

            # ---- REQUIRED PAGE 6: FEEDBACK ----
            feedback_html = f"""
<div class="border-bottom pb-2 mb-3">
  <h2 class="fw-bold mb-1">Feedback &amp; Suggestions — {spec['code']}</h2>
  <p class="text-muted mb-0">We welcome constructive feedback from PNRA colleagues and stakeholders to continuously improve our services.</p>
</div>
<div class="p-4 my-3 rounded-3 bg-dark text-white d-flex flex-column flex-md-row align-items-md-center justify-content-between gap-3">
  <div>
    <h4 class="fw-bold mb-1">Share Your Feedback</h4>
    <p class="mb-0 text-white-50">Email <strong>{dept.slug}@pnra.local</strong> or call <strong>Ext. {spec['ext']}</strong> (Mon–Fri, 8:30–4:30).</p>
  </div>
  <a href="mailto:{dept.slug}@pnra.local" class="btn btn-light fw-semibold px-4 text-nowrap"><i class="bi bi-envelope me-1"></i>Send Email</a>
</div>
<h4 class="fw-bold mt-4 mb-2">Feedback Response Standards</h4>
<div class="table-responsive my-2">
  <table class="table table-striped table-bordered align-middle">
    <thead class="table-light"><tr><th>Channel</th><th>Contact</th><th>Acknowledgement SLA</th><th>Resolution Target</th></tr></thead>
    <tbody>
      <tr><td>Official Email</td><td>{dept.slug}@pnra.local</td><td>1 Working Day</td><td>5 Working Days</td></tr>
      <tr><td>Internal Telephone</td><td>Ext. {spec['ext']}</td><td>Immediate</td><td>2 Working Days</td></tr>
      <tr><td>Written Suggestion Box</td><td>PNRA HQ, {spec['code']} Office</td><td>3 Working Days</td><td>10 Working Days</td></tr>
    </tbody>
  </table>
</div>
<h4 class="fw-bold mt-4 mb-2">Feedback FAQ</h4>
<div class="vstack gap-2 my-2">
  <details class="border rounded-3 p-3 bg-light" open>
    <summary class="fw-semibold" style="cursor:pointer;">Can I submit anonymous suggestions for process improvement?</summary>
    <p class="text-muted small mb-0 mt-2">Yes. Written feedback placed in the directorate suggestion box does not require a name unless you request a direct reply.</p>
  </details>
  <details class="border rounded-3 p-3 bg-light">
    <summary class="fw-semibold" style="cursor:pointer;">How are recurring feedback items tracked?</summary>
    <p class="text-muted small mb-0 mt-2">All suggestions are reviewed quarterly by the Policy &amp; Planning unit and incorporated into upcoming Work Plans.</p>
  </details>
</div>
"""

            # ---- REQUIRED PAGE 7: DIRECTORATE-SPECIFIC RELEVANT PAGE ----
            if spec['slug'] == 'nsd':
                extra_html = f"""
<div class="alert alert-primary border-start border-4 border-primary my-2"><strong>Regulatory Oversight:</strong> Multi-stage licensing and safety assessment framework for nuclear power plants and research reactors.</div>
<h3 class="fw-bold mt-3 mb-2">Licensing Review Stages</h3>
<div class="table-responsive">
  <table class="table table-striped table-bordered align-middle">
    <thead class="table-dark"><tr><th>Stage</th><th>Primary Submission</th><th>Review Focus</th><th>Status</th></tr></thead>
    <tbody>
      <tr><td>Site Evaluation</td><td>Site Evaluation Report (SER)</td><td>Seismic, hydrology &amp; population factors</td><td><span class="badge bg-success">Standardized</span></td></tr>
      <tr><td>Construction</td><td>PSAR &amp; QA Manual</td><td>Design safety, codes &amp; standards</td><td><span class="badge bg-primary">Active</span></td></tr>
      <tr><td>Operating License</td><td>FSAR &amp; Tech Specs</td><td>Commissioning results &amp; emergency plans</td><td><span class="badge bg-primary">Active</span></td></tr>
    </tbody>
  </table>
</div>
<div class="row g-3 my-3">
  <div class="col-md-6"><img src="{g1_img.get_public_url()}" alt="Safety Briefing" class="img-fluid rounded-3 border w-100" style="height:170px;object-fit:cover;"></div>
  <div class="col-md-6"><img src="{g2_img.get_public_url()}" alt="Technical Review" class="img-fluid rounded-3 border w-100" style="height:170px;object-fit:cover;"></div>
</div>
"""
            elif spec['slug'] == 'rpd':
                extra_html = f"""
<div class="alert alert-success border-start border-4 border-success my-2"><strong>Radiation Safety Services:</strong> Licensing and periodic inspection of medical, industrial, and research radiation facilities nationwide.</div>
<h3 class="fw-bold mt-3 mb-2">Licensing &amp; Permit Categories</h3>
<div class="table-responsive">
  <table class="table table-striped table-bordered align-middle">
    <thead class="table-dark"><tr><th>Sector</th><th>Examples</th><th>Validity</th><th>Priority SLA</th></tr></thead>
    <tbody>
      <tr><td>Medical</td><td>Diagnostic X-ray, CT, Radiotherapy</td><td>3 Years</td><td><span class="badge bg-success">Fast Track</span></td></tr>
      <tr><td>Industrial</td><td>Radiography, Gauges, Well Logging</td><td>2 Years</td><td><span class="badge bg-primary">Standard</span></td></tr>
      <tr><td>Research &amp; Education</td><td>University &amp; Lab Sources</td><td>3 Years</td><td><span class="badge bg-info text-dark">Standard</span></td></tr>
    </tbody>
  </table>
</div>
<div class="vstack gap-2 my-3">
  <details class="border rounded-3 p-3 bg-light" open>
    <summary class="fw-semibold" style="cursor:pointer;">When should a licensee apply for renewal?</summary>
    <p class="text-muted small mb-0 mt-2">Submit renewal documentation at least 60 days prior to the expiry date listed on your license certificate.</p>
  </details>
  <details class="border rounded-3 p-3 bg-light">
    <summary class="fw-semibold" style="cursor:pointer;">Are personal dosimetry records mandatory?</summary>
    <p class="text-muted small mb-0 mt-2">Yes. All radiation workers in controlled areas must wear approved dosimeters and retain dose history records.</p>
  </details>
</div>
"""
            elif spec['slug'] == 'hrtd':
                extra_html = f"""
<div class="alert alert-info border-start border-4 border-info my-2"><strong>Capacity Building:</strong> Empowering regulatory staff through technical training, induction courses, and continuous learning.</div>
<h3 class="fw-bold mt-3 mb-2">2026 Training Calendar Highlights</h3>
<div class="border-start border-3 border-primary ps-3 my-3 vstack gap-3">
  <div><span class="badge bg-primary mb-1">March 2026</span><div class="fw-bold">Regulatory Inspection Techniques Workshop</div><div class="small text-muted">Hands-on simulation for newly inducted inspectors.</div></div>
  <div><span class="badge bg-success mb-1">June 2026</span><div class="fw-bold">Radiation Protection Refresher Course</div><div class="small text-muted">Dose assessment, emergency response, and field monitoring.</div></div>
  <div><span class="badge bg-warning text-dark mb-1">October 2026</span><div class="fw-bold">Leadership &amp; Ethics Seminar</div><div class="small text-muted">Management skills for deputy directors and team leads.</div></div>
</div>
<div class="row g-3 my-3">
  <div class="col-md-6"><img src="{g1_img.get_public_url()}" alt="Training Workshop" class="img-fluid rounded-3 border w-100" style="height:170px;object-fit:cover;"></div>
  <div class="col-md-6"><img src="{g2_img.get_public_url()}" alt="Technical Lab" class="img-fluid rounded-3 border w-100" style="height:170px;object-fit:cover;"></div>
</div>
"""
            else:
                extra_html = f"""
<div class="alert alert-dark border-start border-4 border-primary my-2"><strong>Offline-First Intranet:</strong> All portals, file stores, and visual editing tools operate locally without external internet dependencies.</div>
<div class="row g-3 my-2 text-center">
  <div class="col-md-4"><div class="p-3 border rounded-3 bg-light"><div class="fs-2 fw-bold text-success">99.9%</div><div class="small text-muted">Intranet Uptime</div></div></div>
  <div class="col-md-4"><div class="p-3 border rounded-3 bg-light"><div class="fs-2 fw-bold text-primary">100%</div><div class="small text-muted">Local Offline Assets</div></div></div>
  <div class="col-md-4"><div class="p-3 border rounded-3 bg-light"><div class="fs-2 fw-bold text-dark">4 hrs</div><div class="small text-muted">Helpdesk SLA</div></div></div>
</div>
<h4 class="fw-bold mt-4 mb-2">Security &amp; IT Policies</h4>
<ul class="list-group my-2">
  <li class="list-group-item">Never share directorate studio passwords across departments</li>
  <li class="list-group-item">Mark internal memos as <strong>Private</strong> in the File Store</li>
  <li class="list-group-item">Report any suspicious activity immediately to Ext. 2401</li>
</ul>
"""

            draft_html = f"""
<div class="alert alert-secondary my-2"><strong>Draft Page:</strong> Only visible to {spec['code']} editors and Organization Admins until published.</div>
<h3>{spec['code']} 2027 Strategic Draft Notes</h3>
<p>Open this page in the Visual Editor to add blocks, tables, images, or File Store links before publishing.</p>
"""

            p_intro = upsert_page(dept, user, 'introduction', f"Introduction — {spec['code']}", f"Overview and mandate of {spec['name']}.", intro_html, is_home=True)
            p_org = upsert_page(dept, user, 'organigram', f"{spec['code']} Organigram", 'Organizational chart and reporting hierarchy.', organigram_html)
            p_jd = upsert_page(dept, user, 'job-descriptions', f"{spec['code']} Job Descriptions", 'Official role specifications and duties.', jd_html)
            p_wp = upsert_page(dept, user, 'work-plans', f"{spec['code']} Work Plans", 'Annual targets, progress bars, and milestones.', workplans_html)
            p_ar = upsert_page(dept, user, 'annual-reports', f"{spec['code']} Annual Reports", 'Yearly performance & compliance reports archive.', reports_html)
            p_fb = upsert_page(dept, user, 'feedback', f"{spec['code']} Feedback", 'Stakeholder feedback channels, SLAs & FAQs.', feedback_html)
            p_extra = upsert_page(dept, user, spec['extra_slug'], spec['extra_title'], spec['extra_summary'], extra_html)
            upsert_page(dept, user, 'planning-draft', '2027 Draft Notes', 'Sample unpublished draft page.', draft_html, status='draft')

            # Reusable Section template
            ReusableSection.objects.get_or_create(
                department=dept,
                name=f"{spec['code']} Official Callout",
                defaults={
                    'category': 'Saved Sections',
                    'html_content': f'<div class="p-4 rounded-3 border bg-light my-3"><h4 class="fw-bold mb-1">Contact {spec["code"]}</h4><p class="text-muted mb-2">Pakistan Nuclear Regulatory Authority · Ext. {spec["ext"]}</p><a href="/dept/{dept.slug}/p/feedback/" class="btn btn-sm btn-primary">Send Feedback</a></div>',
                    'created_by': user,
                },
            )

            # Nested Department Top Navbar
            DeptTopNavItem.objects.filter(department=dept).delete()
            DeptTopNavItem.objects.create(department=dept, label='Introduction', icon='bi-house', link_type='page', target_page=p_intro, order=1)
            DeptTopNavItem.objects.create(department=dept, label='Organigram', icon='bi-diagram-3', link_type='page', target_page=p_org, order=2)
            plan_root = DeptTopNavItem.objects.create(department=dept, label='Plans & Reports', icon='bi-journal-bookmark', link_type='url', external_url='#', order=3)
            DeptTopNavItem.objects.create(department=dept, parent=plan_root, label='Work Plans', icon='bi-calendar-check', link_type='page', target_page=p_wp, order=1)
            DeptTopNavItem.objects.create(department=dept, parent=plan_root, label='Annual Reports', icon='bi-journal-text', link_type='page', target_page=p_ar, order=2)
            DeptTopNavItem.objects.create(department=dept, parent=plan_root, label='2025 Report (File)', icon='bi-download', link_type='file', target_file=report_2025, order=3)
            DeptTopNavItem.objects.create(department=dept, label=spec['extra_title'].split('&')[0].strip(), icon=spec['extra_icon'], link_type='page', target_page=p_extra, order=4)
            DeptTopNavItem.objects.create(department=dept, label='Feedback', icon='bi-chat-square-text', link_type='page', target_page=p_fb, order=5)

            # Nested Left Menu Bar (Required sections clearly organized!)
            DeptLeftMenuItem.objects.filter(department=dept).delete()
            DeptLeftMenuItem.objects.create(department=dept, label=f"{spec['code']} Core Pages", is_section_header=True, order=1)
            DeptLeftMenuItem.objects.create(department=dept, label='Introduction', icon='bi-info-circle', link_type='page', target_page=p_intro, order=2)
            DeptLeftMenuItem.objects.create(department=dept, label='Organigram', icon='bi-diagram-3', link_type='page', target_page=p_org, order=3)
            DeptLeftMenuItem.objects.create(department=dept, label='Job Descriptions', icon='bi-person-lines-fill', link_type='page', target_page=p_jd, order=4)
            DeptLeftMenuItem.objects.create(department=dept, label='Work Plans', icon='bi-calendar-check', link_type='page', target_page=p_wp, order=5)
            DeptLeftMenuItem.objects.create(department=dept, label='Annual Reports', icon='bi-journal-text', link_type='page', target_page=p_ar, order=6)
            DeptLeftMenuItem.objects.create(department=dept, label='Feedback', icon='bi-chat-square-text', link_type='page', target_page=p_fb, order=7)
            DeptLeftMenuItem.objects.create(department=dept, label='Specialized', is_section_header=True, order=8)
            DeptLeftMenuItem.objects.create(department=dept, label=spec['extra_title'], icon=spec['extra_icon'], link_type='page', target_page=p_extra, order=9)
            DeptLeftMenuItem.objects.create(department=dept, label='Downloads', is_section_header=True, order=10)
            DeptLeftMenuItem.objects.create(department=dept, label='Annual Report 2025', icon='bi-file-earmark-text', link_type='file', target_file=report_2025, order=11)
            DeptLeftMenuItem.objects.create(department=dept, label='Work Plan 2026 CSV', icon='bi-filetype-csv', link_type='file', target_file=workplan_file, order=12)
            DeptLeftMenuItem.objects.create(department=dept, label='News Archive', icon='bi-newspaper', link_type='news', order=13)

            # Moving Latest News Ticker
            NewsItem.objects.filter(department=dept).delete()
            news_entries = [
                (f"{spec['code']} Annual Report 2025 Published", 'policy', True, 'Download the latest edition from Reports.', '', 'file', report_2025),
                (f"2026 Work Plan Mid-Year Review", 'notice', False, 'All units requested to update Q2 progress.', '<p>Submit updated KPI sheets before month end.</p>', 'page', p_wp),
                (f"Stakeholder Feedback Window Open", 'update', False, 'Share process improvement suggestions online.', '', 'page', p_fb),
                (f"Updated {spec['code']} Organigram & JDs", 'update', False, 'Reflects approved 2026 role structure.', '', 'page', p_org),
                (f"{spec['extra_title']} Briefing", 'event', False, 'Internal coordination session next Tuesday.', '<p>Conference Room A, PNRA HQ Islamabad.</p>', 'page', p_extra),
            ]
            for idx, (ntitle, ncat, pinned, summary, body, ltype, target) in enumerate(news_entries):
                NewsItem.objects.create(
                    department=dept,
                    title=ntitle,
                    category=ncat,
                    is_pinned=pinned,
                    summary=summary,
                    body_html=body,
                    publish_date=today - timedelta(days=idx * 3),
                    link_type=ltype,
                    target_file=target if ltype == 'file' else None,
                    target_page=target if ltype == 'page' else None,
                    created_by=user,
                )

        self.stdout.write(self.style.SUCCESS(
            f'PNRA seeding complete! {Department.objects.count()} directorates, '
            f'{Page.objects.count()} pages, {NewsItem.objects.count()} news items, '
            f'{StoredFile.objects.count()} files.'
        ))
        self.stdout.write('PNRA Demo Accounts:')
        self.stdout.write('  Org Admin:    admin / Admin@123       (All Directorates)')
        self.stdout.write('  NSD Admin:    nsd_admin / Dept@123    (Nuclear Safety Directorate only)')
        self.stdout.write('  RPD Admin:    rpd_admin / Dept@123    (Radiation Protection Directorate only)')
        self.stdout.write('  HRTD Admin:   hrtd_admin / Dept@123   (HR & Training Directorate only)')
        self.stdout.write('  ITSD Editor:  itsd_editor / Dept@123  (IT & Security Directorate only, no settings)')
