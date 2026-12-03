from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.promotions.services import loyalty, redemptions, referrals
from apps.promotions.services.pricing import Purchase, quote
from shared.exceptions import Conflict, RuleViolation
from tests.support import data

pytestmark = pytest.mark.django_db

NOW = timezone.now()
WINDOW = {"starts_at": (NOW - timedelta(days=1)).isoformat(), "ends_at": (NOW + timedelta(days=30)).isoformat()}


@pytest.fixture
def sales_manager(make_staff):
    return make_staff("sales_manager")


def campaign(manager, rules, **extra):
    return data(manager.client.post("/api/v1/promotions/campaigns/", {
        "name_ar": "عرض", "name_en": "Offer", **WINDOW, "rules": rules, **extra}, format="json"))


def coupon(manager, **extra):
    return data(manager.client.post("/api/v1/promotions/coupons/", {
        "applies_to": "sale", "kind": "fixed", "value": "500", **WINDOW, **extra}, format="json"))


def sale(amount="20000", **extra) -> Purchase:
    return Purchase(usage="sale", amount=Decimal(amount), **extra)


def test_best_campaign_wins_and_stackable_adds(sales_manager):
    campaign(sales_manager, [{"applies_to": "sale", "kind": "percent", "value": "5"}])
    campaign(sales_manager, [{"applies_to": "sale", "kind": "fixed", "value": "700"}])
    campaign(sales_manager, [{"applies_to": "sale", "kind": "fixed", "value": "100"}], stackable=True)
    result = quote(sale())
    assert [line.amount for line in result.lines] == [Decimal("1000.00"), Decimal("100.00")]
    assert result.final_amount == Decimal("18900.00")


def test_rules_target_cars(sales_manager, seeded_make_model):
    make_id, model_id = seeded_make_model
    campaign(sales_manager, [{"applies_to": "sale", "kind": "percent", "value": "10", "make_id": make_id,
                              "fuel_type": "hybrid", "max_discount": "1500"}])
    assert quote(sale(make_id=make_id, fuel_type="petrol")).total_discount == 0
    hybrid = quote(sale(make_id=make_id, fuel_type="hybrid"))
    assert hybrid.total_discount == Decimal("1500.00")  # 10% capped


def test_rule_targets_are_checked_with_their_owners(sales_manager):
    unknown_make = sales_manager.client.post("/api/v1/promotions/campaigns/", {
        "name_ar": "x", "name_en": "x", **WINDOW,
        "rules": [{"applies_to": "sale", "kind": "percent", "value": "5", "make_id": 99999}]}, format="json")
    assert unknown_make.status_code == 404
    bad_fuel = sales_manager.client.post("/api/v1/promotions/campaigns/", {
        "name_ar": "x", "name_en": "x", **WINDOW,
        "rules": [{"applies_to": "sale", "kind": "percent", "value": "5", "fuel_type": "steam"}]}, format="json")
    assert bad_fuel.status_code == 422
    too_much = sales_manager.client.post("/api/v1/promotions/campaigns/", {
        "name_ar": "x", "name_en": "x", **WINDOW,
        "rules": [{"applies_to": "sale", "kind": "percent", "value": "95"}]}, format="json")
    assert too_much.status_code == 422


def test_managers_only_run_their_own_side(make_staff, branch, make_branch):
    rental_manager = make_staff("rental_manager")
    response = rental_manager.client.post("/api/v1/promotions/coupons/", {
        "applies_to": "sale", "kind": "fixed", "value": "10", **WINDOW}, format="json")
    assert response.status_code == 403
    branch_manager = make_staff("sales_manager", branch, email="branch-sm@dm.test")
    other = make_branch("idlib", name_en="Idlib")
    elsewhere = branch_manager.client.post("/api/v1/promotions/campaigns/", {
        "name_ar": "x", "name_en": "x", **WINDOW,
        "rules": [{"applies_to": "sale", "kind": "fixed", "value": "5", "branch_id": other}]}, format="json")
    assert elsewhere.status_code == 403
    own = campaign(branch_manager, [{"applies_to": "sale", "kind": "fixed", "value": "5"}])
    assert own["rules"][0]["branch_id"] == branch  # tied to the manager's branch by default
    agent = make_staff("sales_agent", branch)
    assert agent.client.get("/api/v1/promotions/campaigns/").status_code == 403


def test_coupon_against_campaign_and_floor(sales_manager, customer):
    campaign(sales_manager, [{"applies_to": "sale", "kind": "fixed", "value": "300"}])
    coupon(sales_manager, code="SPRING", value="500")
    stacking = coupon(sales_manager, code="EXTRA", value="200", stacks_with_campaigns=True)
    alone = quote(sale(customer_user_id=customer.user_id), coupon_code="spring")
    assert [line.kind for line in alone.lines] == ["coupon"] and alone.total_discount == Decimal("500.00")
    stacked = quote(sale(customer_user_id=customer.user_id), coupon_code="EXTRA")
    assert stacked.total_discount == Decimal("500.00") and stacked.coupon_id == stacking["id"]
    floored = quote(sale(customer_user_id=customer.user_id, floor_amount=Decimal("19800")), coupon_code="SPRING")
    assert floored.final_amount == Decimal("19800.00") and "capped_at_floor_price" in floored.notes


def test_coupon_limits_and_personal_coupons(sales_manager, customer, make_customer):
    shared = coupon(sales_manager, code="ONCE", max_redemptions=1)
    personal = coupon(sales_manager, code="FORSAMI", owner_user_id=customer.user_id)
    friend = make_customer("friend@dm.test")
    redemptions.apply(purchase=sale(customer_user_id=customer.user_id), source_type="deal", source_id=1,
                      coupon_code="ONCE")
    with pytest.raises(RuleViolation) as used_up:
        redemptions.apply(purchase=sale(customer_user_id=friend.user_id), source_type="deal", source_id=2,
                          coupon_code="ONCE")
    assert used_up.value.details == {"reason": "coupon_used_up"}
    assert quote(sale(customer_user_id=friend.user_id), coupon_code="FORSAMI").coupon_error == "coupon_unknown"
    assert quote(sale(customer_user_id=customer.user_id), coupon_code="FORSAMI").coupon_id == personal["id"]
    # Cancelling the first deal gives the single use back.
    redemptions.release(source_type="deal", source_id=1)
    redemptions.apply(purchase=sale(customer_user_id=friend.user_id), source_type="deal", source_id=2,
                      coupon_code="ONCE")
    assert shared["id"]


def test_apply_twice_on_the_same_deal_is_refused(sales_manager, customer):
    coupon(sales_manager, code="TWICE", per_customer_limit=5)
    redemptions.apply(purchase=sale(customer_user_id=customer.user_id), source_type="deal", source_id=9,
                      coupon_code="TWICE")
    with pytest.raises(Conflict):
        redemptions.apply(purchase=sale(customer_user_id=customer.user_id), source_type="deal", source_id=9,
                          coupon_code="TWICE")


def test_loyalty_earn_spend_and_refund(customer):
    assert referrals.record_purchase(user_id=customer.user_id, amount=Decimal("18500"), source_type="deal",
                                     source_id=1) == 1850
    assert referrals.record_purchase(user_id=customer.user_id, amount=Decimal("18500"), source_type="deal",
                                     source_id=1) == 0  # retried: not twice
    result = redemptions.apply(purchase=sale("2000", customer_user_id=customer.user_id), source_type="rental",
                               source_id=5, loyalty_points=5000)
    assert result.points_used == 1850 and result.final_amount == Decimal("1815.00")  # 185.00 off, under the 20% cap
    assert loyalty.balance(user_id=customer.user_id) == 0
    redemptions.release(source_type="rental", source_id=5)
    redemptions.release(source_type="rental", source_id=5)  # safe to repeat
    assert loyalty.balance(user_id=customer.user_id) == 1850


def test_referral_rewards_both_once(customer, make_customer):
    code = referrals.stats(user_id=customer.user_id)["code"]
    friend = make_customer("friend@dm.test")
    with pytest.raises(RuleViolation):
        referrals.claim(user_id=customer.user_id, code=code)  # not yourself
    data(friend.client.post("/api/v1/promotions/me/referral/claim/", {"code": code.lower()}, format="json")) \
        if False else friend.client.post("/api/v1/promotions/me/referral/claim/", {"code": code.lower()},
                                         format="json")
    referrals.record_purchase(user_id=friend.user_id, amount=Decimal("100"), source_type="rental", source_id=3)
    referrals.record_purchase(user_id=friend.user_id, amount=Decimal("100"), source_type="rental", source_id=4)
    assert loyalty.balance(user_id=customer.user_id) == 500
    assert loyalty.balance(user_id=friend.user_id) == 200 + 10 + 10
    assert data(customer.client.get("/api/v1/promotions/me/referral/"))["friends_rewarded"] == 1
    late = make_customer("late@dm.test")
    referrals.record_purchase(user_id=late.user_id, amount=Decimal("100"), source_type="rental", source_id=7)
    assert late.client.post("/api/v1/promotions/me/referral/claim/", {"code": code}, format="json").status_code == 422


def test_coupon_check_for_customers(sales_manager, customer):
    coupon(sales_manager, code="WELCOME", description="Welcome gift")
    ok = data(customer.client.post("/api/v1/promotions/coupons/check/", {"code": "welcome", "usage": "sale"},
                                   format="json"))
    assert ok["valid"] and ok["description"] == "Welcome gift"
    wrong = data(customer.client.post("/api/v1/promotions/coupons/check/", {"code": "welcome", "usage": "rental"},
                                      format="json"))
    assert not wrong["valid"] and wrong["reason"] == "coupon_not_for_this"


def test_public_offers_and_batch(sales_manager):
    campaign(sales_manager, [{"applies_to": "sale", "kind": "percent", "value": "3"}])
    assert len(data(APIClient().get("/api/v1/promotions/offers/?usage=sale"))) == 1
    assert data(APIClient().get("/api/v1/promotions/offers/?usage=rental")) == []
    batch = data(sales_manager.client.post("/api/v1/promotions/coupons/batch/", {
        "applies_to": "sale", "kind": "fixed", "value": "50", "count": 25, "prefix": "EID", **WINDOW}, format="json"))
    assert len({c["code"] for c in batch}) == 25 and all(c["code"].startswith("EID") for c in batch)
    assert all(c["max_redemptions"] == 1 for c in batch)


def test_points_adjustment_needs_a_reason_and_a_real_person(sales_manager, customer):
    url = f"/api/v1/promotions/loyalty/{customer.user_id}/"
    assert sales_manager.client.post(url, {"points": 100, "note": " "}, format="json").status_code == 400
    assert data(sales_manager.client.post(url, {"points": 100, "note": "Goodwill"}, format="json"))["balance"] == 100
    assert sales_manager.client.post("/api/v1/promotions/loyalty/999999/", {"points": 1, "note": "x"},
                                     format="json").status_code == 404
    assert sales_manager.client.post(url, {"points": -500, "note": "too much"}, format="json").status_code == 422
    assert customer.client.post(url, {"points": 100, "note": "me"}, format="json").status_code == 403
