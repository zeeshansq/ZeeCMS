# REST API Reference (`/api/v1/`)

All endpoints return a consistent JSON envelope:

**Success:**
```json
{
  "ok": true,
  "data": {},
  "meta": { "count": 1 }
}
```

**Error:**
```json
{
  "ok": false,
  "error": {
    "code": "forbidden",
    "message": "You do not have permission to upload to this department."
  }
}
```

## Endpoints

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/health/` | Public | Liveness check (`status`, `version`, `timestamp`) |
| `GET` | `/api/v1/departments/` | Public | List active directorates |
| `GET` | `/api/v1/departments/<slug>/` | Public | Directorate details & counts (`503` in maintenance) |
| `GET` | `/api/v1/departments/<slug>/pages/` | Public / Scoped | Published pages (or all if authorized for dept) |
| `GET` | `/api/v1/departments/<slug>/news/` | Public | Active non-expired news (`?category=&limit=`) |
| `GET` | `/api/v1/departments/<slug>/files/` | Public / Scoped | Public files (or all if authorized for dept, `?type=`) |
| `POST` | `/api/v1/departments/<slug>/files/upload/` | Session (Dept/Org Admin) | Upload validated file (`multipart/form-data`, `file`, optional `is_public=0\|1`) |
| `GET` | `/api/v1/departments/<slug>/audit/` | Session (Dept/Org Admin) | Recent audit entries scoped strictly to `<slug>` |

## Notes
* Mutation endpoints require Django session authentication and a valid CSRF token (`X-CSRFToken`).
* Cross-department requests always return HTTP `403` with `code: "forbidden"`.
