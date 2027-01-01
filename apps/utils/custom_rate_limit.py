from django_ratelimit.decorators import ratelimit 
from django_ratelimit.exceptions import Ratelimited
from django_ratelimit.core import get_usage
from rest_framework import status 
from rest_framework.response import Response 
from functools import wraps 
from time import time


def email_ip_rate_key(group, request):
    """Rate-limit account email flows per normalized email and client IP."""
    try:
        email = request.data.get("email", "")
    except Exception:
        email = ""
    remote_addr = request.META.get("REMOTE_ADDR", "unknown")
    return f"{remote_addr}:{str(email).strip().lower()}"


def custom_ratelimit(key='user', rate='3/5m', method='POST', block=True):
    """
    Custom ratelimit decorator with friendly Persian message.
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapped_view(request, *args, **kwargs):
            try:
                return ratelimit(
                    key=key,
                    rate=rate,
                    method=method,
                    block=block
                )(view_func)(request, *args, **kwargs)
            except Ratelimited:
                usage = get_usage(
                    request,
                    fn=view_func,
                    key=key,
                    rate=rate,
                    method=method,
                    increment=False,
                ) or {}
                retry_after = max(1, int(usage.get("time_left") or 1))
                limit = int(usage.get("limit") or 0)
                count = int(usage.get("count") or limit)
                response = Response(
                    {
                        "error": {
                            "code": "rate_limit_exceeded",
                            "message": "تعداد درخواست‌ها بیش از حد مجاز است. لطفاً پس از پایان زمان انتظار دوباره تلاش کنید.",
                            "retry_after_seconds": retry_after,
                        }
                    },
                    status=status.HTTP_429_TOO_MANY_REQUESTS
                )
                response["Retry-After"] = str(retry_after)
                response["X-RateLimit-Limit"] = str(limit)
                response["X-RateLimit-Remaining"] = str(max(0, limit - count))
                response["X-RateLimit-Reset"] = str(int(time()) + retry_after)
                return response
        return wrapped_view
    return decorator
