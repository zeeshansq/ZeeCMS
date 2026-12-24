"""Standardized JSON response envelopes for ``/api/v1/``."""

from django.http import JsonResponse


def api_ok(data, status: int = 200, meta: dict | None = None) -> JsonResponse:
    payload = {'ok': True, 'data': data}
    if meta is not None:
        payload['meta'] = meta
    return JsonResponse(payload, status=status)


def api_error(message: str, code: str = 'bad_request', status: int = 400, details=None) -> JsonResponse:
    err = {'code': code, 'message': message}
    if details is not None:
        err['details'] = details
    return JsonResponse({'ok': False, 'error': err}, status=status)
