import re
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.test import Client, TestCase
from django.urls import reverse

from apps.accounts.models import UserProfile
from apps.core.security import sanitize_css, validate_safe_url
from apps.departments.models import Department
from apps.filestore.models import StoredFile
from apps.navigation.models import DeptTopNavItem
from apps.pages.models import Page
from apps.pages.sanitizer import sanitize_html

User = get_user_model()


class ProductionSmokeAndSecurityTests(TestCase):
    def setUp(self):
        self.org_admin = User.objects.create_superuser('orgadmin', 'admin@test.local', 'StrongPass123!')
        UserProfile.objects.update_or_create(user=self.org_admin, defaults={'role': 'org_admin'})

        self.dept_a = Department.objects.create(name='Alpha Directorate', code='ALP', slug='alpha')
        self.dept_b = Department.objects.create(name='Beta Directorate', code='BET', slug='beta')

        self.user_a = User.objects.create_user('alpha_admin', 'a@test.local', 'DeptPass123!')
        UserProfile.objects.update_or_create(user=self.user_a, defaults={'role': 'dept_admin', 'department': self.dept_a})

        self.pub_page_a = Page.objects.create(
            department=self.dept_a, title='Alpha Public Guide', slug='guide',
            status='published', html_content='<p>Public Alpha Content</p>', is_homepage=True,
        )
        self.draft_page_a = Page.objects.create(
            department=self.dept_a, title='Alpha Secret Draft', slug='secret-draft',
            status='draft', html_content='<p>Confidential Draft</p>',
        )
        self.pub_page_b = Page.objects.create(
            department=self.dept_b, title='Beta Public Guide', slug='beta-guide',
            status='published', html_content='<p>Public Beta Content</p>', is_homepage=True,
        )
        self.priv_file_a = StoredFile.objects.create(
            department=self.dept_a, title='Alpha Private Memo', original_name='memo.txt',
            file_type='document', is_public=False,
            file=ContentFile(b'private memo', name='memo.txt'),
        )
        self.client_anon = Client(HTTP_HOST='127.0.0.1')

    def test_healthz_and_robots(self):
        r = self.client_anon.get('/healthz/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['status'], 'ok')

        rb = self.client_anon.get('/robots.txt')
        self.assertEqual(rb.status_code, 200)
        self.assertIn('Disallow: /portal/', rb.content.decode())

    def test_public_pages_render_offline_without_raw_tags(self):
        for url in ['/', '/dept/alpha/', '/dept/alpha/p/guide/', '/search/?q=Alpha']:
            r = self.client_anon.get(url)
            self.assertEqual(r.status_code, 200, f'Unexpected status for {url}')
            html = r.content.decode('utf-8', 'ignore')
            ext = re.findall(r'''(?:src|href)=["'](https?://[^"']+)["']''', html)
            self.assertEqual(ext, [], f'External URL found on {url}: {ext}')
            raw = re.findall(r'\{\s*\{[^}]*\}\s*\}|\{\s*%[^%]*%\s*\}', html)
            self.assertEqual(raw, [], f'Unrendered Django tag on {url}: {raw}')

    def test_search_and_draft_isolation(self):
        # Draft page is 404 to anonymous
        self.assertEqual(self.client_anon.get(self.draft_page_a.get_absolute_url()).status_code, 404)
        # Draft page & private file excluded from anonymous search
        r = self.client_anon.get('/search/?q=Alpha')
        self.assertNotIn(self.draft_page_a.id, [p.id for p in r.context['pages']])
        self.assertNotIn(self.priv_file_a.id, [f.id for f in r.context['files']])
        # Dept search stays scoped to alpha
        rd = self.client_anon.get('/dept/alpha/search/?q=Guide')
        self.assertTrue(all(p.department_id == self.dept_a.id for p in rd.context['pages']))

    def test_direct_media_blocked_and_private_file_enforced(self):
        self.assertEqual(self.client_anon.get('/media/departments/alpha/files/memo.txt').status_code, 403)
        self.assertEqual(self.client_anon.get(self.priv_file_a.get_public_url()).status_code, 403)

    def test_rbac_cross_department_isolation(self):
        c = Client(HTTP_HOST='127.0.0.1')
        c.force_login(self.user_a)
        self.assertEqual(c.get('/portal/alpha/').status_code, 200)
        self.assertEqual(c.get('/portal/beta/').status_code, 403)
        self.assertEqual(c.get('/portal/beta/files/').status_code, 403)
        self.assertEqual(c.get('/portal/beta/audit/?export=csv').status_code, 403)
        self.assertEqual(c.get('/portal/org/users/').status_code, 403)

    def test_audit_csv_export_for_authorized_user(self):
        c = Client(HTTP_HOST='127.0.0.1')
        c.force_login(self.user_a)
        r = c.get('/portal/alpha/audit/?export=csv')
        self.assertEqual(r.status_code, 200)
        self.assertIn('text/csv', r['Content-Type'])

    def test_html_and_css_sanitization(self):
        cleaned = sanitize_html('<div class="p-2"><a href="https://example.com">Link</a><script>alert(1)</script></div>')
        self.assertNotIn('<script', cleaned)
        self.assertIn('noopener noreferrer', cleaned)
        self.assertNotIn('</style>', sanitize_css('body{color:red;}</style><script>alert(1)</script>'))
        self.assertEqual(validate_safe_url('javascript:alert(1)', '#'), '#')

    def test_nav_tree_groups_children_under_parent(self):
        parent = DeptTopNavItem.objects.create(department=self.dept_a, label='Parent Group', link_type='url', external_url='#', order=2)
        DeptTopNavItem.objects.create(department=self.dept_a, parent=parent, label='Child Item', link_type='page', target_page=self.pub_page_a, order=1)
        c = Client(HTTP_HOST='127.0.0.1')
        c.force_login(self.user_a)
        r = c.get(reverse('departments:studio_nav', kwargs={'dept_slug': 'alpha'}))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.context['top_roots']), 1)
        self.assertEqual([ch.label for ch in r.context['top_roots'][0].tree_children], ['Child Item'])
