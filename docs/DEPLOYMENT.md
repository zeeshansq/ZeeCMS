# Production Deployment Checklist

## 1. Environment Setup
1. Copy `.env.example` to `.env.production`.
2. Generate a unique 64-char secret key:
   ```powershell
   C:\venv\envcms\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
3. Set `DJANGO_ENV=production`, `DJANGO_DEBUG=False`, `SHOW_DEMO_CREDENTIALS=False`, and your exact intranet domain(s) in `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS`.
4. Confirm `ALLOW_DIRECT_MEDIA_SERVING=False` so private File Store files cannot bypass permissions.

## 2. Checks, Tests, Migrations & Static Files
```powershell
$env:ENV_FILE=".env.production"
C:\venv\envcms\Scripts\python.exe manage.py check --deploy
C:\venv\envcms\Scripts\python.exe manage.py test apps.core
C:\venv\envcms\Scripts\python.exe manage.py migrate --noinput
C:\venv\envcms\Scripts\python.exe manage.py collectstatic --noinput
```

## 3. Running with a Production WSGI Server
- **Windows (Waitress)**: Use [run_production.ps1](file:///c:/py-projects/cms/deploy/run_production.ps1) (requires `waitress` installed in the venv).
- **Linux (Gunicorn)**:
  ```bash
  ENV_FILE=.env.production gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 4 --timeout 60
  ```

## 4. Reverse Proxy (Nginx / IIS)
* Use [nginx.conf.example](file:///c:/py-projects/cms/deploy/nginx.conf.example) as a starting point.
* Serve `/static/` from `staticfiles/`.
* **BLOCK** direct requests to `/media/departments/*/files/*` (must go through Django's `filestore:serve_file`).
* Terminate TLS (HTTPS) before enabling `SECURE_SSL_REDIRECT=True`, `SECURE_HSTS_SECONDS=31536000`, and `USE_X_FORWARDED_PROTO=True`.
* Only set `TRUST_X_FORWARDED_FOR=True` when running behind a trusted reverse proxy that strips spoofed client headers.

## 5. Monitoring & Scheduled Maintenance
* Readiness probe: `GET /healthz/` returns `200 {"status": "ok"}` when the database is reachable (`503` otherwise).
* Rotating logs are written to `logs/cms.log` (5 MB × 5 backups).
* Run periodically to enforce `AUDIT_LOG_MAX_DAYS`:
  ```powershell
  C:\venv\envcms\Scripts\python.exe manage.py prune_audit_logs
  ```
