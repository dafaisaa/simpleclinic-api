from django.core.cache import cache
from ninja.errors import HttpError


def check_rate_limit(request, scope: str = "global", limit: int = 20, period: int = 60):
    """
    Rate limiter berbasis cache Django.
    Mengembalikan HTTP 429 jika jumlah request dalam `period` detik melebihi `limit`.
    """
    auth_user = getattr(request, "auth", None)
    if auth_user and hasattr(auth_user, "id"):
        ident = f"user:{auth_user.id}"
    else:
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
        ip = forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR", "127.0.0.1")
        ident = f"ip:{ip}"

    cache_key = f"throttle:{scope}:{ident}"
    current_count = cache.get(cache_key, 0)

    if current_count >= limit:
        raise HttpError(
            429,
            f"Rate limit terlampaui untuk endpoint '{scope}' (maksimal {limit} request per {period} detik). Silakan coba lagi nanti.",
        )

    if current_count == 0:
        cache.set(cache_key, 1, timeout=period)
    else:
        cache.set(cache_key, current_count + 1, timeout=period)