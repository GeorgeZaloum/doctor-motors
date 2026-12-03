from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.identity.rest.urls import auth_urls, customer_urls, staff_urls

from . import health, schema  # noqa: F401  schema registers the OpenAPI auth extension

urlpatterns = [
    path("health/", health.health, name="health"),
    path("ready/", health.ready, name="ready"),
    path("api/v1/auth/", include(auth_urls)),
    path("api/v1/customers/", include(customer_urls)),
    path("api/v1/staff/", include(staff_urls)),
    path("api/v1/branches/", include("apps.branches.rest.urls")),
    path("api/v1/audit/", include("apps.audit.rest.urls")),
    path("api/v1/catalog/", include("apps.catalog.rest.urls")),
    path("api/v1/promotions/", include("apps.promotions.rest.urls")),
    path("api/v1/billing/", include("apps.billing.rest.urls")),
    path("api/v1/acquisitions/", include("apps.acquisitions.rest.urls")),
    path("api/v1/sales/", include("apps.sales.rest.urls")),
    path("api/v1/rentals/", include("apps.rentals.rest.urls")),
    path("api/v1/notifications/", include("apps.notifications.rest.urls")),
    path("api/v1/insights/", include("apps.insights.rest.urls")),
    path("api/v1/storefront/", include("apps.storefront.rest.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]

handler400 = "config.errors.bad_request"
handler403 = "config.errors.permission_denied"
handler404 = "config.errors.not_found"
handler500 = "config.errors.server_error"

if settings.DEBUG or settings.ADMIN_ENABLED:
    urlpatterns.insert(0, path("admin/", admin.site.urls))
if settings.DEBUG:  # public media (car photos) in development; a web server serves it in production
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
