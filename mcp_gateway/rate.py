import time

from django.core.cache import cache


def allow_request(connection):
    limit = int(connection.rate_limit_per_minute or 60)
    bucket = int(time.time()) // 60
    key = f'mcp-rl:{connection.id}:{bucket}'
    try:
        current = cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=70)
        current = 1
    else:
        cache.touch(key, timeout=70)
    return current <= limit
