"""Customer profiles (KYC): the person fills them in; staff check the documents and mark the license verified."""
from datetime import date, timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from shared.exceptions import NotFound, RuleViolation
from shared.uploads import clean_image

from ..models import CustomerDocument, CustomerProfile, LinkPurpose, StaffAssignment, User
from . import account_mail, links
from .users import find_by_email, get_user, normalize_email

PROFILE_FIELDS = ("national_id", "date_of_birth", "city", "address", "driving_license_number",
                  "driving_license_expiry")
LICENSE_FIELDS = {"driving_license_number", "driving_license_expiry"}
MAX_DOCUMENTS = 10


def profile(*, user_id: int) -> CustomerProfile:
    get_user(user_id=user_id)
    return CustomerProfile.objects.select_related("user").get_or_create(user_id=user_id)[0]


def customer_profile(*, user_id: int) -> CustomerProfile:
    """For staff screens: a customer's profile. Staff members' own data is not reachable this way."""
    if StaffAssignment.objects.filter(user_id=user_id).exists():
        raise NotFound("Customer not found.")
    return profile(user_id=user_id)


def customer_documents(*, user_id: int) -> QuerySet[CustomerDocument]:
    customer_profile(user_id=user_id)
    return documents(user_id=user_id)


def customer_document(*, user_id: int, document_id: int) -> CustomerDocument:
    customer_profile(user_id=user_id)
    return document(user_id=user_id, document_id=document_id)


@transaction.atomic
def update_own(*, user_id: int, **fields) -> CustomerProfile:
    """Changing the license data clears an earlier verification: staff must look again."""
    record = profile(user_id=user_id)
    changed = [name for name in PROFILE_FIELDS if name in fields and getattr(record, name) != fields[name]]
    born = fields.get("date_of_birth")
    if born and born > date.today():
        raise RuleViolation("The date of birth cannot be in the future.")
    for name in changed:
        setattr(record, name, fields[name])
    if LICENSE_FIELDS & set(changed):
        record.license_verified_at = None
        record.license_verified_by_user_id = None
        changed += ["license_verified_at", "license_verified_by_user_id"]
    if changed:
        record.save(update_fields=[*changed, "updated_at"])
    return record


@transaction.atomic
def add_document(*, user_id: int, kind: str, upload) -> CustomerDocument:
    if CustomerDocument.objects.filter(user_id=user_id).count() >= MAX_DOCUMENTS:
        raise RuleViolation("Too many documents. Delete an old one first.")
    return CustomerDocument.objects.create(user=get_user(user_id=user_id), kind=kind, file=clean_image(upload))


def documents(*, user_id: int) -> QuerySet[CustomerDocument]:
    return CustomerDocument.objects.filter(user_id=user_id)


def document(*, user_id: int, document_id: int) -> CustomerDocument:
    found = CustomerDocument.objects.filter(pk=document_id, user_id=user_id).first()
    if found is None:
        raise NotFound("Document not found.")
    return found


@transaction.atomic
def delete_own_document(*, user_id: int, document_id: int) -> None:
    found = document(user_id=user_id, document_id=document_id)
    found.file.delete(save=False)
    found.delete()


@transaction.atomic
def verify_license(*, actor_id: int, user_id: int) -> CustomerProfile:
    record = customer_profile(user_id=user_id)
    if not record.driving_license_number or not record.driving_license_expiry:
        raise RuleViolation("The customer has not entered a driving license yet.")
    if record.driving_license_expiry < date.today():
        raise RuleViolation("The driving license has expired.")
    if not documents(user_id=user_id).filter(kind="driving_license").exists():
        raise RuleViolation("Ask the customer to upload a photo of the license first.")
    record.license_verified_at = timezone.now()
    record.license_verified_by_user_id = actor_id
    record.save(update_fields=["license_verified_at", "license_verified_by_user_id", "updated_at"])
    return record


def directory(*, search: str | None = None) -> QuerySet[User]:
    """People who are customers (anyone without a staff role), for staff screens. Business data only."""
    rows = (User.objects.exclude(pk__in=StaffAssignment.objects.values("user_id"))
            .select_related("customer_profile").order_by("-date_joined", "-id"))
    if search:
        term = search.strip()
        rows = rows.filter(Q(full_name__icontains=term) | Q(email__icontains=term) | Q(phone__icontains=term))
    return rows


def license_is_valid(*, user_id: int) -> bool:
    record = CustomerProfile.objects.filter(user_id=user_id).first()
    return bool(record and record.license_verified_at and record.driving_license_expiry
                and record.driving_license_expiry >= date.today())


@transaction.atomic
def register_walk_in(*, email: str, full_name: str, phone: str = "") -> tuple[User, bool]:
    """A customer at the counter without an account: staff create it, the person chooses the password from
    the emailed link. An address that already has an account is returned as it is - never changed."""
    existing = find_by_email(email=email)
    if existing is not None:
        return existing, False
    user = User.objects.create_user(email=normalize_email(email), full_name=full_name.strip(), phone=phone.strip())
    CustomerProfile.objects.create(user=user)
    token = links.issue(user=user, purpose=LinkPurpose.SET_PASSWORD,
                        lifetime=timedelta(days=settings.INVITATION_TTL_DAYS))
    account_mail.send(user=user, kind="customer_welcome", token=token)
    return user, True
