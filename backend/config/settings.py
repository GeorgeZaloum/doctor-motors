"""Project settings. Every environment-specific value comes from the environment (or `.env`)."""
from datetime import timedelta
from pathlib import Path

from .env import env, env_bool, env_list, load_env_file
from .observability import init_error_tracking

BASE_DIR = Path(__file__).resolve().parent.parent
load_env_file(BASE_DIR / ".env")

DEBUG = env_bool("DJANGO_DEBUG", False)
SECRET_KEY = env("DJANGO_SECRET_KEY") or ("insecure-dev-only-key-never-use-in-production" if DEBUG else "")
if not SECRET_KEY:
    raise RuntimeError("DJANGO_SECRET_KEY must be set when DJANGO_DEBUG is false.")
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    # domain modules (bottom of the dependency graph first)
    "apps.messaging",
    "apps.audit",
    "apps.identity",
    "apps.branches",
    "apps.catalog",
    "apps.promotions",
    "apps.billing",
    "apps.acquisitions",
    "apps.sales",
    "apps.rentals",
    "apps.notifications",
    "apps.insights",
    "apps.storefront",
]

MIDDLEWARE = [
    "config.observability.RequestIdMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "config.middleware.AuditTrailMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

if env("DB_ENGINE", "postgresql") == "sqlite":
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("DB_NAME", "doctor_motors"),
            "USER": env("DB_USER", "doctor_motors_app"),
            "PASSWORD": env("DB_PASSWORD"),
            "HOST": env("DB_HOST", "localhost"),
            "PORT": env("DB_PORT", "5432"),
            "ATOMIC_REQUESTS": False,
            "CONN_MAX_AGE": int(env("DB_CONN_MAX_AGE", "60")),
            "CONN_HEALTH_CHECKS": env_bool("DB_CONN_HEALTH_CHECKS", True),
        }
    }

AUTH_USER_MODEL = "identity.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Arabic first, English second. Content is stored in both languages (name_ar / name_en); API errors
# carry a stable `code` the web app translates.
LANGUAGE_CODE = "ar"
LANGUAGES = [("ar", "العربية"), ("en", "English")]
TIME_ZONE = env("TIME_ZONE", "Asia/Damascus")
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# Public media (car photos) is served under MEDIA_URL; private uploads (ID documents, damage evidence)
# live under PRIVATE_MEDIA_ROOT and are only ever streamed by an authorised API view.
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"
PRIVATE_MEDIA_ROOT = Path(env("PRIVATE_MEDIA_ROOT", str(BASE_DIR / "private_media")))
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
MAX_IMAGE_BYTES = int(env("MAX_IMAGE_BYTES", str(8 * 1024 * 1024)))
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["config.authentication.SessionAwareJWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_PAGINATION_CLASS": "shared.pagination.EnvelopePagination",
    "PAGE_SIZE": 20,
    "EXCEPTION_HANDLER": "shared.exception_handler.envelope_exception_handler",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_CLASSES": ["shared.throttling.PublicRateThrottle"],
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(env("JWT_ACCESS_MINUTES", "30"))),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=int(env("JWT_REFRESH_DAYS", "7"))),
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Doctor Motors API",
    "DESCRIPTION": "Car sales, purchase and rental backend (modular monolith). Arabic and English.",
    "VERSION": "0.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "ENUM_NAME_OVERRIDES": {
        "VehicleStatusEnum": "apps.catalog.vocabulary.VehicleStatus",
        "TransferStatusEnum": "apps.catalog.models.TransferStatus",
        "InspectionStatusEnum": "apps.catalog.models.InspectionStatus",
        "DocumentKindEnum": "apps.identity.models.DocumentKind",
        "DiscountKindEnum": "apps.promotions.models.DiscountKind",
        "UsageEnum": "apps.catalog.vocabulary.Usage",
        "AppliesToEnum": "apps.promotions.models.AppliesTo",
        "InvoiceKindEnum": "apps.billing.models.InvoiceKind",
        "LineKindEnum": "apps.billing.models.LineKind",
        "PayableKindEnum": "apps.billing.models.PayableKind",
        "InvoiceStatusEnum": "apps.billing.models.InvoiceStatus",
        "PaymentStatusEnum": "apps.billing.models.PaymentStatus",
        "PayableStatusEnum": "apps.billing.models.PayableStatus",
        "RefundStatusEnum": "apps.billing.models.RefundStatus",
        "PlanStatusEnum": "apps.billing.models.PlanStatus",
        "PaymentMethodEnum": "apps.billing.models.PaymentMethod",
        "SellRequestStatusEnum": "apps.acquisitions.models.RequestStatus",
        "OfferStatusEnum": "apps.acquisitions.models.OfferStatus",
        "CreditStatusEnum": "apps.acquisitions.models.CreditStatus",
        "DealStatusEnum": "apps.sales.models.DealStatus",
        "LeadSourceEnum": "apps.sales.models.LeadSource",
        "BookingStatusEnum": "apps.rentals.models.BookingStatus",
        "ExtraKindEnum": "apps.rentals.models.ExtraKind",
        "ChargeKindEnum": "apps.rentals.models.ChargeKind",
        "VehicleSourceEnum": "apps.catalog.vocabulary.SOURCE_CHOICES",
        "LeadStatusEnum": "apps.sales.models.LeadStatus",
        "TestDriveStatusEnum": "apps.sales.models.TestDriveStatus",
        "ReservationStatusEnum": "apps.sales.models.ReservationStatus",
        "SlotKindEnum": "apps.storefront.models.SlotKind",
    },
}

EMAIL_BACKEND = env("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", "localhost")
EMAIL_PORT = int(env("EMAIL_PORT", "587"))
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
EMAIL_TIMEOUT = 20
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "no-reply@doctor-motors.local")
FRONTEND_URL = env("FRONTEND_URL", "http://localhost:3000")
ADMIN_ENABLED = env_bool("DJANGO_ADMIN", False)

INVITATION_TTL_DAYS = int(env("INVITATION_TTL_DAYS", "7"))
EMAIL_VERIFICATION_TTL_HOURS = int(env("EMAIL_VERIFICATION_TTL_HOURS", "48"))
AUTH_THROTTLE_RATE = env("AUTH_THROTTLE_RATE", "20/min")
AUTH_ACCOUNT_THROTTLE_RATE = env("AUTH_ACCOUNT_THROTTLE_RATE", "10/min")
PASSWORD_RESET_THROTTLE_RATE = env("PASSWORD_RESET_THROTTLE_RATE", "3/hour")
SIGNUP_THROTTLE_RATE = env("SIGNUP_THROTTLE_RATE", "5/hour")
ANON_THROTTLE_RATE = env("ANON_THROTTLE_RATE", "120/min")  # requests without a session, per client
MFA_CHALLENGE_MINUTES = int(env("MFA_CHALLENGE_MINUTES", "5"))
BFF_SHARED_SECRET = env("BFF_SHARED_SECRET", "dev-bff-secret" if DEBUG else "")
SETTINGS_ENCRYPTION_KEY = env("SETTINGS_ENCRYPTION_KEY", "")

# Business settings
CURRENCY = env("CURRENCY", "USD")  # every price in the system is in this currency
STOCK_AGING_DAYS = int(env("STOCK_AGING_DAYS", "60"))  # listed longer than this: in the aging report
LOYALTY_POINTS_PER_UNIT = int(env("LOYALTY_POINTS_PER_UNIT", "10"))  # 1 point for every 10 of currency paid
LOYALTY_POINT_VALUE = env("LOYALTY_POINT_VALUE", "0.10")  # what one point is worth when spent
LOYALTY_MAX_SHARE_PERCENT = int(env("LOYALTY_MAX_SHARE_PERCENT", "20"))  # points pay at most this share of a price
REFERRAL_BONUS_POINTS = int(env("REFERRAL_BONUS_POINTS", "500"))  # to the referrer, on the friend's first purchase
REFERRAL_WELCOME_POINTS = int(env("REFERRAL_WELCOME_POINTS", "200"))  # to the friend, at the same moment
# Payments: Stripe Checkout (test mode in development). Empty gateway = Stripe when STRIPE_SECRET_KEY is set,
# else the sandbox in DEBUG only; outside DEBUG without a key, online payment is refused (fails closed).
BILLING_PAYMENT_GATEWAY = env("BILLING_PAYMENT_GATEWAY", "")
STRIPE_SECRET_KEY = env("STRIPE_SECRET_KEY", "")
STRIPE_WEBHOOK_SECRET = env("STRIPE_WEBHOOK_SECRET", "")
STRIPE_API_BASE = env("STRIPE_API_BASE", "")
BILLING_CHECKOUT_MINUTES = int(env("BILLING_CHECKOUT_MINUTES", "30"))
INVOICE_DUE_DAYS = int(env("INVOICE_DUE_DAYS", "3"))
INSTALLMENT_GRACE_DAYS = int(env("INSTALLMENT_GRACE_DAYS", "5"))
INSTALLMENT_LATE_FEE_PERCENT = env("INSTALLMENT_LATE_FEE_PERCENT", "2")
INSTALLMENT_MAX_MONTHS = int(env("INSTALLMENT_MAX_MONTHS", "60"))
INSTALLMENT_MIN_DOWN_PERCENT = int(env("INSTALLMENT_MIN_DOWN_PERCENT", "20"))
# Buying cars from people
ACQUISITION_MARGIN_PERCENT = int(env("ACQUISITION_MARGIN_PERCENT", "15"))  # we buy this much under retail
ACQUISITION_OFFER_HOURS = int(env("ACQUISITION_OFFER_HOURS", "72"))  # how long a binding offer stands
TRADE_IN_CREDIT_DAYS = int(env("TRADE_IN_CREDIT_DAYS", "30"))  # how long a trade-in credit can be used
# Sales
RESERVATION_DEPOSIT = env("RESERVATION_DEPOSIT", "500")  # refundable, holds a car
RESERVATION_PAY_MINUTES = int(env("RESERVATION_PAY_MINUTES", "30"))  # time to pay the deposit
RESERVATION_HOLD_HOURS = int(env("RESERVATION_HOLD_HOURS", "48"))  # how long a paid reservation holds the car
SALES_COMMISSION_PERCENT = env("SALES_COMMISSION_PERCENT", "1")  # of the final price, owed to the agent when paid
TEST_DRIVE_MINUTES = int(env("TEST_DRIVE_MINUTES", "30"))
# Rentals
RENTAL_PAY_MINUTES = int(env("RENTAL_PAY_MINUTES", "30"))  # time to pay a new booking
RENTAL_ONE_WAY_FEE = env("RENTAL_ONE_WAY_FEE", "50")  # returning the car to another branch
RENTAL_FREE_CANCEL_HOURS = int(env("RENTAL_FREE_CANCEL_HOURS", "24"))  # later: one day is kept
RENTAL_LATE_GRACE_MINUTES = int(env("RENTAL_LATE_GRACE_MINUTES", "60"))
RENTAL_REFUEL_SERVICE_PERCENT = env("RENTAL_REFUEL_SERVICE_PERCENT", "20")  # on top of the fuel price
RENTAL_FUEL_FEE_PER_EIGHTH = env("RENTAL_FUEL_FEE_PER_EIGHTH", "8")  # missing fuel, per 1/8 tank
RENTAL_NO_SHOW_HOURS = int(env("RENTAL_NO_SHOW_HOURS", "24"))  # not picked up this long after the start
RENTAL_MAX_DAYS = int(env("RENTAL_MAX_DAYS", "90"))
# Notifications: email through Django's EMAIL_* settings; WhatsApp through Twilio when TWILIO_ACCOUNT_SID is
# set (otherwise the WhatsApp text only goes to the log).
TWILIO_ACCOUNT_SID = env("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = env("TWILIO_AUTH_TOKEN", "")
TWILIO_WHATSAPP_FROM = env("TWILIO_WHATSAPP_FROM", "whatsapp:+14155238886")  # Twilio's sandbox number
INSTALLMENT_REMINDER_DAYS = int(env("INSTALLMENT_REMINDER_DAYS", "3"))  # remind this many days before a due date
# Shared cache (rate-limit counters, the home-page offers). Redis when REDIS_URL is set - in memory, one round trip
# per counter; without it the database cache, which costs every anonymous request ~4 queries and a transaction
# (QA load test 2026-12-03). Development keeps Django's per-process memory cache.
REDIS_URL = env("REDIS_URL", "")
if REDIS_URL:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": REDIS_URL,
                          "KEY_PREFIX": "dm", "TIMEOUT": 300}}
elif not DEBUG:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.db.DatabaseCache", "LOCATION": "app_cache"}}

# Logs go to stdout (Docker / the process manager collects them); every line carries the request id.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"request_id": {"()": "config.observability.RequestIdFilter"}},
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s [%(request_id)s] %(name)s %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain", "filters": ["request_id"]}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {"api.errors": {"handlers": ["console"], "level": "ERROR", "propagate": False}},
}

# Error tracking: Sentry when SENTRY_DSN is set (no personal data is sent - see config/observability.py).
SENTRY_DSN = env("SENTRY_DSN", "")
init_error_tracking(dsn=SENTRY_DSN, environment=env("SENTRY_ENVIRONMENT", "development" if DEBUG else "production"),
                    release=env("APP_RELEASE", ""), traces_sample_rate=float(env("SENTRY_TRACES_SAMPLE_RATE", "0")))

if not DEBUG:
    if BILLING_PAYMENT_GATEWAY.endswith("SandboxGateway"):
        raise RuntimeError("The sandbox payment gateway marks invoices paid for free: never use it with DEBUG off.")
    if not BFF_SHARED_SECRET:
        raise RuntimeError("BFF_SHARED_SECRET must be set with DEBUG off (the web app's server shares it).")
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "same-origin"
    X_FRAME_OPTIONS = "DENY"
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = env_bool("DJANGO_SECURE_COOKIES", True)
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SSL_REDIRECT", False)
    SECURE_REDIRECT_EXEMPT = [r"^health/$", r"^ready/$"]  # the container probes itself over plain HTTP
    SECURE_HSTS_SECONDS = int(env("DJANGO_HSTS_SECONDS", "0"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("DJANGO_HSTS_SUBDOMAINS", False)  # only if every subdomain is HTTPS
    SECURE_HSTS_PRELOAD = env_bool("DJANGO_HSTS_PRELOAD", False)
    if env_bool("DJANGO_BEHIND_PROXY", False):
        SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
