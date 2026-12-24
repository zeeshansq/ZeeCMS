# Production Deployment Checklist

## 1. Environment Setup
1. Copy `.env.example` to `.env.production`.
2. Generate a unique 64-char secret key:
   ```powershell
   C:\venv\envcms\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
3. Set `DJANGO_ENV=production`, `DJANGO_DEBUG=False`, `SHOW_DEMO_CREDENTIALS=False`, and your exact intranet domain(s) in `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS`.
4. Confirm `ALLOW_DIRECT_MEDIA_SERVING=False` so private File Store files cannot bypass permissions.

## 2. Database & Static Files
```powershell
$env:ENV_FILE=".env.production"
C:\venv\envcms\Scripts\python.exe manage.py check --deploy
C:\venv\envcms\Scripts\python.exe manage.py migrate
C:\venv\envcms\Scripts\python.exe manage.py collectstatic --noinput
```

## 3. Reverse Proxy (Nginx / IIS)
* Serve `/static/` from `staticfiles/`.
* **BLOCK** direct requests to `/media/departments/*/files/*` (must go through Django's `filestore:serve_file`).
* Terminate TLS (HTTPS) before enabling `SECURE_SSL_REDIRECT=True` and `SECURE_HSTS_SECONDS=31536000`.
* Only set `TRUST_X_FORWARDED_FOR=True` when running behind a trusted reverse proxy that strips spoofed client headers.

## 4. Scheduled Maintenance
Run periodically to enforce `AUDIT_LOG_MAX_DAYS`:
```powershell
C:\venv\envcms\Scripts\python.exe manage.py prune_audit_logs
```
