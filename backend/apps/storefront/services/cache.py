"""The public showcase is read on every home-page visit, so it is kept for a minute and dropped on any change.
A car sold or an offer ended in between shows for at most that minute."""
from django.core.cache import cache

KEY = "storefront:showcase:v1"
SECONDS = 60


def remember(build):
    value = cache.get(KEY)
    if value is None:
        value = build()
        cache.set(KEY, value, SECONDS)
    return value


def forget() -> None:
    cache.delete(KEY)
