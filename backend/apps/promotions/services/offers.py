"""Managing campaigns, their rules and coupons.

A sales manager runs offers for car sales, a rental manager for rentals, the system admin for both. A
manager tied to a branch may only target that branch. Targets (make, model, branch, body, fuel) are checked
with their owners, so a rule can never point at something that does not exist.
"""
import secrets
from decimal import Decimal

from django.db import transaction
from django.db.models import QuerySet

from apps.branches.public import get_branch
from apps.catalog.public import ensure_make_and_model, is_known_option
from shared.context import RequestContext
from shared.exceptions import AccessDenied, Conflict, NotFound, RuleViolation
from shared.roles import Role

from ..models import AppliesTo, Campaign, Coupon, CouponRedemption, DiscountKind, DiscountRule
from .pricing import normalize_code

RUNS = {
    Role.SYSTEM_ADMIN: {AppliesTo.SALE, AppliesTo.RENTAL, AppliesTo.BOTH},
    Role.SALES_MANAGER: {AppliesTo.SALE},
    Role.RENTAL_MANAGER: {AppliesTo.RENTAL},
}
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
MAX_BULK = 500


def _ensure_may_run(actor: RequestContext, applies_to: str) -> None:
    if applies_to not in RUNS.get(actor.role, set()):
        raise AccessDenied("You cannot run offers for this.")


def _check_value(kind: str, value: Decimal) -> None:
    if value <= 0 or (kind == DiscountKind.PERCENT and value > 90):
        raise RuleViolation("A percentage is between 0 and 90; a fixed amount is above 0.")


def _check_window(starts_at, ends_at) -> None:
    if ends_at <= starts_at:
        raise RuleViolation("An offer must end after it starts.")


def _check_targets(actor: RequestContext, targets: dict) -> None:
    ensure_make_and_model(make_id=targets.get("make_id"), model_id=targets.get("model_id"))
    for kind, name in (("body_types", "body_type"), ("fuel_types", "fuel_type"), ("conditions", "condition")):
        if targets.get(name) and not is_known_option(kind=kind, value=targets[name]):
            raise RuleViolation(f"Unknown {name}.")
    branch_id = targets.get("branch_id")
    if actor.branch_id is not None and branch_id != actor.branch_id:
        raise AccessDenied("You can only run offers for your own branch.")
    if branch_id is not None:
        get_branch(branch_id=branch_id)


@transaction.atomic
def create_campaign(*, actor: RequestContext, rules: list[dict], **fields) -> Campaign:
    if not rules:
        raise RuleViolation("A campaign needs at least one rule.")
    _check_window(fields["starts_at"], fields["ends_at"])
    campaign = Campaign.objects.create(created_by_user_id=actor.user_id, **fields)
    for rule in rules:
        add_rule(actor=actor, campaign_id=campaign.id, **rule)
    return campaign


def _campaign(actor: RequestContext, campaign_id: int) -> Campaign:
    campaign = Campaign.objects.prefetch_related("rules").filter(pk=campaign_id).first()
    if campaign is None or any(r.applies_to not in RUNS.get(actor.role, set()) for r in campaign.rules.all()):
        raise NotFound("Campaign not found.")
    return campaign


@transaction.atomic
def add_rule(*, actor: RequestContext, campaign_id: int, applies_to: str, kind: str, value: Decimal,
             **targets) -> DiscountRule:
    _ensure_may_run(actor, applies_to)
    _check_value(kind, value)
    if actor.branch_id is not None and targets.get("branch_id") is None:
        targets["branch_id"] = actor.branch_id
    _check_targets(actor, targets)
    campaign = Campaign.objects.filter(pk=campaign_id).first()
    if campaign is None:
        raise NotFound("Campaign not found.")
    return DiscountRule.objects.create(campaign=campaign, applies_to=applies_to, kind=kind, value=value, **targets)


@transaction.atomic
def remove_rule(*, actor: RequestContext, campaign_id: int, rule_id: int) -> None:
    campaign = _campaign(actor, campaign_id)
    if campaign.rules.count() <= 1:
        raise RuleViolation("A campaign keeps at least one rule; end the campaign instead.")
    if not campaign.rules.filter(pk=rule_id).delete()[0]:
        raise NotFound("Rule not found.")


@transaction.atomic
def update_campaign(*, actor: RequestContext, campaign_id: int, **fields) -> Campaign:
    campaign = _campaign(actor, campaign_id)
    for name, value in fields.items():
        setattr(campaign, name, value)
    _check_window(campaign.starts_at, campaign.ends_at)
    campaign.save()
    return campaign


def campaigns(*, actor: RequestContext) -> QuerySet[Campaign]:
    allowed = RUNS.get(actor.role, set())
    return Campaign.objects.prefetch_related("rules").exclude(rules__applies_to__in=set(AppliesTo) - allowed).distinct()


def _new_code(prefix: str) -> str:
    return f"{prefix}{''.join(secrets.choice(CODE_ALPHABET) for _ in range(8))}"


@transaction.atomic
def create_coupon(*, actor: RequestContext, code: str = "", **fields) -> Coupon:
    _ensure_may_run(actor, fields["applies_to"])
    _check_value(fields["kind"], fields["value"])
    _check_window(fields["starts_at"], fields["ends_at"])
    code = normalize_code(code) or _new_code("DM")
    if Coupon.objects.filter(code=code).exists():
        raise Conflict("This coupon code already exists.")
    return Coupon.objects.create(code=code, created_by_user_id=actor.user_id, **fields)


@transaction.atomic
def create_coupon_batch(*, actor: RequestContext, count: int, prefix: str, **fields) -> list[Coupon]:
    """Single-use codes for a mailing or an event: each code works once. Checked once, inserted in one batch."""
    if not 1 <= count <= MAX_BULK:
        raise RuleViolation(f"Between 1 and {MAX_BULK} codes at a time.")
    _ensure_may_run(actor, fields["applies_to"])
    _check_value(fields["kind"], fields["value"])
    _check_window(fields["starts_at"], fields["ends_at"])
    fields.update(max_redemptions=1, per_customer_limit=1)
    prefix = normalize_code(prefix)[:8]
    codes: set[str] = set()
    for _round in range(5):  # 8 random characters: a clash with an existing code is rare, so one round is usual
        wanted = {_new_code(prefix) for _ in range(count - len(codes))}
        codes |= wanted - set(Coupon.objects.filter(code__in=wanted).values_list("code", flat=True))
        if len(codes) >= count:
            break
    else:
        raise Conflict("Could not make enough new codes. Try again.")
    return Coupon.objects.bulk_create([Coupon(code=code, created_by_user_id=actor.user_id, **fields)
                                       for code in sorted(codes)[:count]])


@transaction.atomic
def set_coupon_active(*, actor: RequestContext, coupon_id: int, is_active: bool) -> Coupon:
    coupon = Coupon.objects.select_for_update().filter(pk=coupon_id).first()
    if coupon is None or coupon.applies_to not in RUNS.get(actor.role, set()):
        raise NotFound("Coupon not found.")
    coupon.is_active = is_active
    coupon.save(update_fields=["is_active", "updated_at"])
    return coupon


def coupons(*, actor: RequestContext) -> QuerySet[Coupon]:
    return Coupon.objects.filter(applies_to__in=RUNS.get(actor.role, set()))


def redemptions(*, actor: RequestContext, coupon_id: int) -> QuerySet[CouponRedemption]:
    coupon = Coupon.objects.filter(pk=coupon_id, applies_to__in=RUNS.get(actor.role, set())).first()
    if coupon is None:
        raise NotFound("Coupon not found.")
    return coupon.redemptions.all()
