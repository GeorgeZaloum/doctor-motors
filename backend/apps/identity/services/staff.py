"""Staff management by the system admin.

The admin decides who holds which role in which branch, and may suspend or restore an account. The admin
never sets anyone's password, email, name or phone, never sees sessions, sign-in history or two-step
secrets, and cannot act as someone else: those stay with the person.
"""
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.branches.public import get_branch
from shared.exceptions import NotFound, RuleViolation

from ..models import CustomerProfile, LinkPurpose, StaffAssignment, User
from ..roles import BRANCH_BOUND_ROLES, COMPANY_WIDE_ROLES, STAFF_ROLES, Role
from . import account_mail, links
from .sessions import end_all_sessions
from .users import find_by_email, get_user, normalize_email, set_password


def _check_role_and_branch(role: str, branch_id: int | None) -> None:
    if role not in STAFF_ROLES:
        raise RuleViolation("Unknown staff role.")
    if role in BRANCH_BOUND_ROLES and branch_id is None:
        raise RuleViolation("This role works inside one branch: choose the branch.")
    if role in COMPANY_WIDE_ROLES and branch_id is not None:
        raise RuleViolation("This role works across every branch and cannot be tied to one.")
    if branch_id is not None:
        branch = get_branch(branch_id=branch_id)  # NotFound for an unknown branch
        if not branch.is_active:
            raise RuleViolation("This branch is closed.")


def _active_admins() -> int:
    return StaffAssignment.objects.filter(role=Role.SYSTEM_ADMIN, user__is_active=True).count()


@transaction.atomic
def invite(*, actor_id: int, email: str, full_name: str, role: str, branch_id: int | None = None,
           phone: str = "") -> StaffAssignment:
    """A new address gets an account and a set-password link; an existing account gets the role and a notice
    (its owner keeps their own name, phone and password - the admin's typing never overwrites them)."""
    _check_role_and_branch(role, branch_id)
    user = find_by_email(email=email)
    if user is not None and StaffAssignment.objects.filter(user=user).exists():
        raise RuleViolation("This person already has a staff role. Change it instead.")
    if user is None:
        user = User.objects.create_user(email=normalize_email(email), full_name=full_name.strip(), phone=phone.strip())
        CustomerProfile.objects.create(user=user)
        token = links.issue(user=user, purpose=LinkPurpose.SET_PASSWORD,
                            lifetime=timedelta(days=settings.INVITATION_TTL_DAYS))
        account_mail.send(user=user, kind="invitation", token=token)
    else:
        account_mail.send(user=user, kind="staff_role_granted", role=role)
    return StaffAssignment.objects.create(user=user, role=role, branch_id=branch_id, assigned_by_user_id=actor_id)


def _assignment_for_update(user_id: int) -> StaffAssignment:
    assignment = StaffAssignment.objects.select_for_update().select_related("user").filter(user_id=user_id).first()
    if assignment is None:
        raise NotFound("Staff member not found.")
    return assignment


@transaction.atomic
def change(*, actor_id: int, user_id: int, role: str, branch_id: int | None) -> StaffAssignment:
    """Takes effect at once: the person's open sessions end and they sign in again with the new role."""
    _check_role_and_branch(role, branch_id)
    assignment = _assignment_for_update(user_id)
    if assignment.role == Role.SYSTEM_ADMIN and role != Role.SYSTEM_ADMIN and _active_admins() <= 1:
        raise RuleViolation("The company must keep at least one system admin.")
    if user_id == actor_id and role != assignment.role:
        raise RuleViolation("You cannot change your own role.")
    assignment.role, assignment.branch_id, assignment.assigned_by_user_id = role, branch_id, actor_id
    assignment.save(update_fields=["role", "branch_id", "assigned_by_user_id", "updated_at"])
    return assignment


@transaction.atomic
def remove(*, actor_id: int, user_id: int) -> None:
    """The person keeps their account, as a customer."""
    assignment = _assignment_for_update(user_id)
    if user_id == actor_id:
        raise RuleViolation("You cannot remove your own role.")
    if assignment.role == Role.SYSTEM_ADMIN and _active_admins() <= 1:
        raise RuleViolation("The company must keep at least one system admin.")
    assignment.delete()


@transaction.atomic
def set_active(*, actor_id: int, user_id: int, active: bool) -> User:
    """Suspending ends every session and closes every open link of that person."""
    if user_id == actor_id:
        raise RuleViolation("You cannot suspend your own account.")
    user = get_user(user_id=user_id)
    is_admin = StaffAssignment.objects.filter(user=user, role=Role.SYSTEM_ADMIN).exists()
    if not active and is_admin and user.is_active and _active_admins() <= 1:
        raise RuleViolation("The company must keep at least one system admin.")
    user.is_active = active
    user.save(update_fields=["is_active"])
    if not active:
        end_all_sessions(user_id=user.id)
        links.close_open(user_id=user.id)
    return user


def staff_list(*, role: str | None = None, branch_id: int | None = None, search: str | None = None,
               ) -> QuerySet[StaffAssignment]:
    rows = StaffAssignment.objects.select_related("user").order_by("user__full_name", "id")
    if role:
        rows = rows.filter(role=role)
    if branch_id is not None:
        rows = rows.filter(branch_id=branch_id)
    if search:
        rows = rows.filter(Q(user__full_name__icontains=search) | Q(user__email__icontains=search))
    return rows


def get_assignment(*, user_id: int) -> StaffAssignment | None:
    return StaffAssignment.objects.filter(user_id=user_id).first()


@transaction.atomic
def bootstrap_system_admin(*, email: str, full_name: str, password: str) -> User:
    """For the `create_system_admin` command: the very first admin, with a password typed on the server."""
    user = find_by_email(email=email)
    if user is None:
        user = User(email=normalize_email(email), full_name=full_name)
        set_password(user=user, password=password)
        CustomerProfile.objects.create(user=user)
    else:
        set_password(user=user, password=password)
    user.email_verified_at = user.email_verified_at or timezone.now()
    user.is_active = True
    user.save(update_fields=["email_verified_at", "is_active"])
    StaffAssignment.objects.update_or_create(user=user, defaults={"role": Role.SYSTEM_ADMIN, "branch_id": None})
    return user
