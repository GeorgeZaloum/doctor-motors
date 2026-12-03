import calendar
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.billing.public import InvoicePaid, create_installment_plan
from apps.notifications import handlers
from apps.notifications.services import delivery, reminders
from tests.support import data

pytestmark = pytest.mark.django_db


@pytest.fixture
def car(make_listed_car):
    return make_listed_car()


def pay(customer, invoice_id, run_on_commit):
    with run_on_commit():
        payment = data(customer.client.post(f"/api/v1/billing/me/invoices/{invoice_id}/checkout/",
                                            {"return_path": "/ar/account"}, format="json"))
        data(customer.client.post(f"/api/v1/billing/me/payments/{payment['id']}/confirm/"))


def kinds(customer) -> list[str]:
    return [n["kind"] for n in data(customer.client.get("/api/v1/notifications/"))]


def test_reservation_journey_notifies_in_the_inbox_by_email_and_whatsapp(customer, car, mailoutbox, run_on_commit):
    with run_on_commit():
        reservation = data(customer.client.post("/api/v1/sales/me/reservations/", {"vehicle_id": car["id"]},
                                                format="json"))
    pay(customer, reservation["invoice_id"], run_on_commit)
    assert set(kinds(customer)) == {"invoice_issued", "payment_received", "reservation_confirmed"}
    assert data(customer.client.get("/api/v1/notifications/unread-count/"))["unread"] == 3
    mailoutbox.clear()
    sent, failed = delivery.send_due()
    assert (sent, failed) == (6, 0)  # three emails, three WhatsApp messages (logged without Twilio)
    arabic = [m for m in mailoutbox if customer.email in m.to]
    assert len(arabic) == 3 and all("دكتور موتورز" not in m.subject or "Doctor Motors" in m.subject for m in arabic)
    assert any("وصلتنا دفعتك" in m.subject for m in arabic)  # the customer's language is Arabic


def test_read_and_preferences(customer, car, mailoutbox, run_on_commit):
    data(customer.client.patch("/api/v1/notifications/preferences/", {"email": False, "whatsapp": False},
                               format="json"))
    with run_on_commit():
        data(customer.client.post("/api/v1/sales/me/reservations/", {"vehicle_id": car["id"]}, format="json"))
    first = data(customer.client.get("/api/v1/notifications/"))[0]
    mailoutbox.clear()
    assert delivery.send_due() == (0, 0)  # nothing goes out when both channels are off
    data(customer.client.post(f"/api/v1/notifications/{first['id']}/read/"))
    assert data(customer.client.get("/api/v1/notifications/unread-count/"))["unread"] == 0


def test_people_only_see_their_own_inbox(customer, make_customer, car, run_on_commit):
    with run_on_commit():
        data(customer.client.post("/api/v1/sales/me/reservations/", {"vehicle_id": car["id"]}, format="json"))
    other = make_customer("other@dm.test")
    note = data(customer.client.get("/api/v1/notifications/"))[0]
    assert data(other.client.get("/api/v1/notifications/")) == []
    assert other.client.post(f"/api/v1/notifications/{note['id']}/read/").status_code == 404


def test_a_repeated_event_notifies_once(customer):
    event = InvoicePaid(invoice_id=99, kind="sale", source_type="sale_deal", source_id=1,
                        customer_user_id=customer.user_id, branch_id=1, total=Decimal("100.00"),
                        paid_at=timezone.now())
    handlers.on_invoice_paid(event)
    handlers.on_invoice_paid(event)
    assert kinds(customer) == ["payment_received"]


def test_wishlist_price_drop_alert(customer, car, make_staff, run_on_commit):
    data(customer.client.post("/api/v1/sales/me/wishlist/", {"vehicle_id": car["id"]}, format="json"))
    manager = make_staff("sales_manager", car["branch_id"], email="price-mgr@dm.test")
    with run_on_commit():
        data(manager.client.patch(f"/api/v1/catalog/vehicles/{car['id']}/", {"list_price": "17500.00"},
                                  format="json"))
    note = data(customer.client.get("/api/v1/notifications/"))[0]
    assert note["kind"] == "wishlist_price_drop" and "17500.00" in note["body_en"] and note["link"].endswith(
        f"/cars/{car['id']}")


def next_month(day):
    month = day.month % 12 + 1
    year = day.year + (1 if day.month == 12 else 0)
    return day.replace(year=year, month=month, day=min(day.day, calendar.monthrange(year, month)[1]))


def test_installment_reminder_once(customer, branch, settings):
    create_installment_plan(external_key="remind-plan", customer_user_id=customer.user_id, branch_id=branch,
                            source_type="sale_deal", source_id=77, price=Decimal("10000"), down_payment=Decimal("2000"),
                            months=4, annual_rate_percent=Decimal("0"))
    today = timezone.localdate()
    settings.INSTALLMENT_REMINDER_DAYS = (next_month(today) - today).days  # the first installment's due date
    assert reminders.remind_installments() == 1
    assert reminders.remind_installments() == 0
    assert "installment_reminder" in kinds(customer)
