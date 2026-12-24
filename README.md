# ZeeCMS — Offline Multi-Department Organization CMS (PNRA)

A **100% offline**, role-isolated **Django 6.1** Content Management System built for multi-department organizations such as the **Pakistan Nuclear Regulatory Authority (PNRA)**. Every frontend asset (Bootstrap 5, Bootstrap Icons, GrapesJS, SortableJS, HTMX) is vendored locally under `static/vendor/` — **zero external CDNs required at runtime**.

## Quick Start (Development)

```powershell
# 1. Activate virtualenv (or install pinned deps)
C:\venv\envcms\Scripts\python.exe -m pip install -r requirements.txt

# 2. Configure environment
Copy-Item .env.example .env

# 3. Migrate & seed PNRA demo data
C:\venv\envcms\Scripts\python.exe manage.py migrate
C:\venv\envcms\Scripts\python.exe manage.py seed_demo

# 4. Run development server
C:\venv\envcms\Scripts\python.exe manage.py runserver
```

Open `http://127.0.0.1:8000/`.

## Seeded PNRA Accounts (Dev Only)

| Username | Password | Role | Scope |
| :--- | :--- | :--- | :--- |
| `admin` | `Admin@123` | Organization Admin | All directorates, Common Navbar, Audit Logs |
| `nsd_admin` | `Dept@123` | Directorate Portal Admin | Nuclear Safety Directorate (`NSD`) only |
| `rpd_admin` | `Dept@123` | Directorate Portal Admin | Radiation Protection Directorate (`RPD`) only |
| `hrtd_admin` | `Dept@123` | Directorate Portal Admin | HR & Training Directorate (`HRTD`) only |
| `itsd_editor` | `Dept@123` | Directorate Content Editor | IT & Security (`ITSD`) only (no settings) |

## Key Documentation

* [Architecture Guide](docs/ARCHITECTURE.md) — Clean folder layout, isolation model, service layer, state store
* [API v1 Reference](docs/API.md) — Versioned JSON API endpoints, auth, response envelopes
* [Deployment Guide](docs/DEPLOYMENT.md) — `.env.production` checklist, PostgreSQL, reverse proxy rules

## Useful Commands

```powershell
# System & production deploy check
C:\venv\envcms\Scripts\python.exe manage.py check
$env:ENV_FILE=".env.production"; C:\venv\envcms\Scripts\python.exe manage.py check --deploy

# Prune old audit logs (uses AUDIT_LOG_MAX_DAYS from .env)
C:\venv\envcms\Scripts\python.exe manage.py prune_audit_logs
```
