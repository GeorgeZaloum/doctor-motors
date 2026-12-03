from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.files.storage import FileSystemStorage
from django.conf import settings
from django.db import models
from django.utils import timezone

from shared.fields import EncryptedTextField
from shared.models import TimeStampedModel

from .roles import STAFF_ROLE_CHOICES


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra):
        if not email:
            raise ValueError("Email is required.")
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra):
        extra.update(is_staff=True, is_superuser=True)
        return self.create_user(email, password, **extra)


class Language(models.TextChoices):
    ARABIC = "ar", "العربية"
    ENGLISH = "en", "English"


class User(AbstractBaseUser, PermissionsMixin):
    """A person who can sign in. A staff role, if any, lives in StaffAssignment."""

    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=32, blank=True)
    preferred_language = models.CharField(max_length=2, choices=Language.choices, default=Language.ARABIC)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    # Part of every token's stamp: bumping it ends every session of this person.
    session_generation = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)  # Django admin (development only), not a business role
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        ordering = ["id"]

    def __str__(self) -> str:
        return self.email


class StaffAssignment(TimeStampedModel):
    """The one staff role a person holds, optionally limited to one branch (owned by `branches`)."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="staff_assignment")
    role = models.CharField(max_length=32, choices=STAFF_ROLE_CHOICES)
    branch_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    assigned_by_user_id = models.BigIntegerField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["role", "branch_id"], name="identity_staff_role_idx")]


class LinkPurpose(models.TextChoices):
    SET_PASSWORD = "set_password", "Set password (invitation)"
    RESET_PASSWORD = "reset_password", "Reset password"
    VERIFY_EMAIL = "verify_email", "Verify email"


class OneTimeLink(TimeStampedModel):
    """A single-use emailed token. Only its SHA-256 is stored."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="links")
    purpose = models.CharField(max_length=16, choices=LinkPurpose.choices)
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)


class MfaDevice(TimeStampedModel):
    """A TOTP authenticator. The secret is encrypted at rest; recovery codes are stored hashed."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="mfa_device")
    secret_encrypted = models.TextField()
    confirmed_at = models.DateTimeField(null=True, blank=True)
    last_used_step = models.BigIntegerField(default=0)  # a code is accepted once: no replay
    recovery_code_hashes = models.JSONField(default=list)


class LoginEvent(models.Model):
    """Sign-in history. Personal security data: only the person themself can read it."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="login_events")
    at = models.DateTimeField(auto_now_add=True)
    succeeded = models.BooleanField()
    ip_address = models.CharField(max_length=64, blank=True)
    user_agent = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-at", "-id"]


class CustomerProfile(TimeStampedModel):
    """What the company needs to know to sell or rent to a person (KYC)."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="customer_profile")
    # Personal identifiers are encrypted at rest (shared.fields); their length limits live in the serializers.
    national_id = EncryptedTextField(blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    city = models.CharField(max_length=80, blank=True)
    address = models.CharField(max_length=250, blank=True)
    driving_license_number = EncryptedTextField(blank=True)
    driving_license_expiry = models.DateField(null=True, blank=True)
    # Set by staff after checking the uploaded documents; any change to the license data clears it.
    license_verified_at = models.DateTimeField(null=True, blank=True)
    license_verified_by_user_id = models.BigIntegerField(null=True, blank=True)


def private_storage() -> FileSystemStorage:
    return FileSystemStorage(location=settings.PRIVATE_MEDIA_ROOT, base_url=None)


class DocumentKind(models.TextChoices):
    NATIONAL_ID = "national_id", "National ID"
    DRIVING_LICENSE = "driving_license", "Driving license"
    PASSPORT = "passport", "Passport"


class CustomerDocument(TimeStampedModel):
    """A scan of an identity document. Stored outside the public media folder."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="documents")
    kind = models.CharField(max_length=20, choices=DocumentKind.choices)
    file = models.FileField(upload_to="identity/documents/", storage=private_storage)

    class Meta:
        ordering = ["-id"]
