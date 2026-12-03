"""Health endpoints for the load balancer and the container (composition root; no module, no business rule).

    /health/   200 while the process answers - touches nothing else, so a slow database never restarts it
    /ready/    200 when the database and the cache answer, else 503 - only ready instances get traffic

Plain Django views: no authentication, no throttling, and no internal details in the answer.
"""
import logging

from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

logger = logging.getLogger(__name__)


@never_cache
@require_GET
def health(request):
    return JsonResponse({"status": "ok"})


@never_cache
@require_GET
def ready(request):
    failed = []
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:  # noqa: BLE001 - any failure means "not ready"; the reason goes to the log only
        logger.exception("readiness: database unreachable")
        failed.append("database")
    try:
        cache.set("ready-probe", "1", 5)
        if cache.get("ready-probe") != "1":
            raise RuntimeError("cache did not keep the probe value")
    except Exception:  # noqa: BLE001
        logger.exception("readiness: cache unreachable")
        failed.append("cache")
    if failed:
        return JsonResponse({"status": "unavailable", "failed": failed}, status=503)
    return JsonResponse({"status": "ok"})
