# Architecture Overview

## Folder Structure

```text
cms/
├── config/
│   ├── env.py                 # Zero-dependency .env loader & typed env helpers
│   ├── settings.py            # Environment-driven Django settings
│   └── urls.py                # Root URLs, media protection, error handlers (403/404/500)
├── apps/
│   ├── accounts/              # UserProfile roles & strict isolation decorators
│   ├── core/                  # OrgSettings, CommonTopNavItem, security helpers, seed_demo
│   ├── departments/
│   │   ├── models.py          # Department portal theme, hero, ticker & SEO config
│   │   ├── services.py        # Business logic layer shared by HTML views & API v1
│   │   └── views.py           # Thin request/response views
│   ├── navigation/            # DeptTopNavItem & DeptLeftMenuItem (nested & sortable)
│   ├── pages/                 # Page, PageRevision, ReusableSection & nh3 HTML sanitizer
│   ├── news/                  # NewsItem ticker & archive
│   ├── filestore/             # Isolated FileFolder, FileCategory, StoredFile & safe serving
│   ├── audit/                 # AuditLog model, signals, viewers & prune_audit_logs command
│   └── api/                   # Versioned JSON API (/api/v1/) with standardized envelopes
├── static/
│   ├── css/cms.css            # Global stylesheet
│   ├── js/cms-ui.js           # Shared UI utilities (escapeHtml, copyText, apiFetch)
│   ├── js/editor/             # Editor state store (editor-state.js)
│   └── vendor/                # Offline local assets (Bootstrap, Icons, GrapesJS, HTMX, SortableJS)
├── templates/
│   ├── components/            # Reusable partials (_messages.html, _status_badge.html)
│   ├── accounts/              # Login template
│   ├── department/            # Public directorate portal templates
│   ├── studio/                # Org Admin Hub, Directorate Studio & Visual Editor
│   └── 403.html / 404.html / 500.html
├── docs/                      # ARCHITECTURE.md, API.md, DEPLOYMENT.md
├── .env / .env.example / .env.production
└── requirements.txt
```

## Separation of Concerns

1. **Configuration (`config/env.py` + `.env*`)**: All secrets, hosts, upload rules, cookie flags, DB settings, email backend, and feature toggles live outside Python code.
2. **Business Logic (`apps/departments/services.py` + `apps/core/security.py`)**: Nav privacy filtering, page creation/saving/revision pruning, active news queries, file upload validation, CSS/URL sanitization, and unique slug generation are centralized and reused across HTML views and `/api/v1/`.
3. **Strict Department Isolation**:
   * Enforced at the **decorator layer** (`require_department_access`, `require_department_admin`, `require_org_admin`).
   * Enforced at the **model layer** (`clean()` checks prevent cross-department FK links).
   * Enforced at the **storage layer** (`media/departments/<slug>/files/*` is blocked from direct `/media/` access and served strictly through `filestore:serve_file`).
4. **Frontend Utilities & State**:
   * `window.CmsUI` (`static/js/cms-ui.js`) centralizes XSS escaping, offline clipboard fallback, and JSON error handling.
   * `window.CmsEditorState` (`static/js/editor/editor-state.js`) tracks editor dirty/saving/status/modal state with an unsaved-changes guard.
