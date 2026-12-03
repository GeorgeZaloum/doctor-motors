from datetime import date, datetime, timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.branches.public import get_branch
from apps.branches.services.branches import ensure_offers
from apps.branches.services.hours import is_open_at, window
from shared.exceptions import NotFound, RuleViolation
from tests.support import data

pytestmark = pytest.mark.django_db


def next_weekday(weekday: int) -> date:
    today = timezone.localdate()
    return today + timedelta(days=(weekday - today.weekday()) % 7 or 7)


def test_public_list_shows_open_branches_with_hours(make_branch):
    make_branch()
    closed = make_branch("aleppo", name_en="Aleppo", is_active=False)
    rows = APIClient().get("/api/v1/branches/").json()["data"]
    assert [row["code"] for row in rows] == ["damascus-mezzeh"]
    assert len(rows[0]["hours"]) == 6
    assert APIClient().get(f"/api/v1/branches/{closed}/").status_code == 404


def test_only_the_admin_changes_branches(branch, make_staff):
    manager = make_staff("sales_manager")
    assert manager.client.patch(f"/api/v1/branches/manage/{branch}/", {"name_en": "X"}, format="json").status_code == 403
    assert APIClient().post("/api/v1/branches/manage/", {}, format="json").status_code == 401


def test_duplicate_code_is_a_conflict(admin, branch):
    payload = {"code": "damascus-mezzeh", "name_ar": "x", "name_en": "x", "city_ar": "x", "city_en": "x",
               "address_ar": "x", "address_en": "x"}
    assert admin.client.post("/api/v1/branches/manage/", payload, format="json").status_code == 409


def test_opening_window_and_holidays(admin, branch):
    friday = next_weekday(4)  # no hours on Fridays in the fixture
    monday = next_weekday(0)
    assert window(branch_id=branch, day=friday) is None
    opens, closes = window(branch_id=branch, day=monday)
    assert (opens.hour, closes.hour) == (9, 21)
    at = timezone.make_aware(datetime.combine(monday, datetime.min.time()).replace(hour=10))
    assert is_open_at(branch_id=branch, at=at)
    data(admin.client.post("/api/v1/branches/manage/holidays/", {"date": str(monday), "name_ar": "عيد",
                                                                  "name_en": "Eid"}, format="json"))
    assert window(branch_id=branch, day=monday) is None  # a company-wide holiday closes every branch
    assert not is_open_at(branch_id=branch, at=at)


def test_hours_must_open_before_closing(admin, branch):
    bad = {"days": [{"weekday": 0, "opens": "18:00", "closes": "09:00"}]}
    assert admin.client.put(f"/api/v1/branches/manage/{branch}/hours/", bad, format="json").status_code == 422


def test_public_api_rules(make_branch):
    rentals_only = make_branch("homs", name_en="Homs", offers_sales=False)
    assert get_branch(branch_id=rentals_only).offers_sales is False
    with pytest.raises(RuleViolation):
        ensure_offers(branch_id=rentals_only, service="sales")
    assert ensure_offers(branch_id=rentals_only, service="rentals").id == rentals_only
    with pytest.raises(NotFound):
        get_branch(branch_id=987654)
