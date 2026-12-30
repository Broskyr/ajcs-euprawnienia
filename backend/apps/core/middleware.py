import time
import uuid
from django.conf import settings
from django.contrib.auth import logout
from django.http import JsonResponse


def get_client_ip(request):
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "")


class CorrelationIdMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        corr_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
        request.correlation_id = corr_id
        response = self.get_response(request)
        response["X-Correlation-ID"] = corr_id
        return response


class SessionInactivityMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            timeout = getattr(settings, "SESSION_INACTIVITY_TIMEOUT_SECONDS", 1800)
            now = time.time()
            last_activity = request.session.get("_last_activity_ts")
            if last_activity and (now - last_activity) > timeout:
                logout(request)
                if request.path.startswith("/api/"):
                    return JsonResponse(
                        {"detail": "Sesja wygasła z powodu bezczynności. Zaloguj się ponownie."},
                        status=401,
                    )
            else:
                request.session["_last_activity_ts"] = now
        return self.get_response(request)


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.setdefault("X-Content-Type-Options", "nosniff")
        response.setdefault("X-Frame-Options", "DENY")
        response.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response
