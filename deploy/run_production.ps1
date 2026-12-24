<#
.SYNOPSIS
  Production startup & verification script for ZeeCMS on Windows.
.DESCRIPTION
  Runs Django deployment checks, applies migrations, collects static assets,
  and serves the app with Waitress (recommended offline WSGI server on Windows)
  if installed in the virtual environment.
#>
param(
  [string]$EnvFile = ".env.production",
  [string]$BindHost = "0.0.0.0",
  [int]$Port = 8000,
  [int]$Threads = 8
)

$ErrorActionPreference = "Stop"
$Python = "C:\venv\envcms\Scripts\python.exe"
if (-not (Test-Path $Python)) {
  throw "Virtualenv Python not found at $Python"
}

$env:ENV_FILE = $EnvFile
Write-Host "Using ENV_FILE=$env:ENV_FILE" -ForegroundColor Cyan

& $Python manage.py check --deploy
if ($LASTEXITCODE -ne 0) { throw "check --deploy failed." }

& $Python manage.py migrate --noinput
if ($LASTEXITCODE -ne 0) { throw "migrate failed." }

& $Python manage.py collectstatic --noinput
if ($LASTEXITCODE -ne 0) { throw "collectstatic failed." }

& $Python -c "import waitress" 2>$null
if ($LASTEXITCODE -eq 0) {
  Write-Host "Starting Waitress WSGI server on ${BindHost}:${Port} (${Threads} threads)..." -ForegroundColor Green
  & $Python -m waitress --host=$BindHost --port=$Port --threads=$Threads config.wsgi:application
} else {
  Write-Warning "Waitress is not installed yet (pip install waitress). Refusing to run Django runserver in production."
  Write-Host "To install offline from wheel cache or PyPI: $Python -m pip install waitress" -ForegroundColor Yellow
  exit 1
}
