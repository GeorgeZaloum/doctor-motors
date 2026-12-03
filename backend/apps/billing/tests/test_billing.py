from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.billing.models import Invoice, InvoiceKind, LineKind, Payment
from apps.billing.services import deposits, installments, invoices, ledger, payables
from apps.billing.services.invoices import Line
from apps.billing.services.online_payments import expire_stale_online_payments
from shared.exceptions import RuleViolation
from tests.support import data

pytestmark = pytest.mark.django_db


def sale_invoice(customer, branch, key="deal-1", amount="20000") -> Invoice:
    return invoices.issue(external_key=key, kind=InvoiceKind.SALE, customer_user_id=customer.user_id,
                          branch_id=branch, source_type="sale_deal", source_id=1, lines=[
                              Line(LineKind.VEHICLE, "تويوتا كورولا 2021", "Toyota Corolla 2021", Decimal(amount)),
                              Line(LineKind.DISCOUNT, "عرض", "Offer", Decimal("-500"))])


@pytest.fixture
def accountant(make_staff):
    return make_staff("accountant")


def test_issue_is_idempotent_and_booked(customer, branch):
    first = sale_invoice(customer, branch)
    again = sale_invoice(customer, branch)
    assert first.id == again.id and first.total == Decimal("19500.00") and first.number.startswith("INV-")
    rows = {row["code"]: row for row in ledger.trial_balance()}
    assert rows["1100"]["balance"] == Decimal("19500.00")
    assert rows["4000"]["balance"] == Decimal("-19500.00")


def test_customer_sees_only_own_invoices(customer, make_customer, branch):
    invoice = sale_invoice(customer, branch)
    other = make_customer("other@dm.test")
    assert [row["id"] for row in data(customer.client.get("/api/v1/billing/me/invoices/"))] == [invoice.id]
    assert data(other.client.get("/api/v1/billing/me/invoices/")) == []
    assert other.client.get(f"/api/v1/billing/me/invoices/{invoice.id}/").status_code == 404
    assert other.client.post(f"/api/v1/billing/me/invoices/{invoice.id}/checkout/", {"return_path": "/ar/me"},
                             format="json").status_code == 404


def test_my_invoices_by_ids_and_open_never_cross_customers(customer, make_customer, branch):
    mine = sale_invoice(customer, branch)
    other = make_customer("other@dm.test")
    theirs = sale_invoice(other, branch, key="deal-2")
    found = data(customer.client.get(f"/api/v1/billing/me/invoices/?ids={mine.id},{theirs.id}"))
    assert [row["id"] for row in found] == [mine.id]  # someone else's id is simply not in the answer
    assert [row["id"] for row in data(customer.client.get("/api/v1/billing/me/invoices/?open=true"))] == [mine.id]
    assert customer.client.get("/api/v1/billing/me/invoices/?ids=1,x").status_code == 400
    assert customer.client.get("/api/v1/billing/me/invoices/?ids=" + ",".join(["1"] * 101)).status_code == 400


def test_my_lists_are_paginated(customer, branch):
    for number in range(3):
        sale_invoice(customer, branch, key=f"deal-{number}")
    body = customer.client.get("/api/v1/billing/me/invoices/?page_size=2&page=2").json()
    assert len(body["data"]) == 1 and body["pagination"] == {**body["pagination"], "count": 3, "page": 2, "pages": 2}


def test_online_payment_end_to_end(customer, branch, run_on_commit, settings):
    invoice = sale_invoice(customer, branch)
    payment = data(customer.client.post(f"/api/v1/billing/me/invoices/{invoice.id}/checkout/",
                                        {"return_path": "/ar/account/invoices"}, format="json"))
    assert payment["status"] == "pending" and payment["checkout_url"].startswith(f"{settings.FRONTEND_URL}/ar/")
    with run_on_commit():
        confirmed = data(customer.client.post(f"/api/v1/billing/me/payments/{payment['id']}/confirm/"))
    assert confirmed["status"] == "succeeded" and confirmed["receipt_number"].startswith("RCP-")
    detail = data(customer.client.get(f"/api/v1/billing/me/invoices/{invoice.id}/"))
    assert detail["status"] == "paid" and detail["balance"] == "0.00"
    assert Invoice.objects.get(pk=invoice.id).paid_at is not None  # InvoicePaid went out with it (sales tests follow it)


def test_open_redirects_are_refused(customer, branch):
    invoice = sale_invoice(customer, branch)
    for bad in ("https://evil.test/", "//evil.test", "\\\\evil"):
        response = customer.client.post(f"/api/v1/billing/me/invoices/{invoice.id}/checkout/", {"return_path": bad},
                                        format="json")
        assert response.status_code == 422


def test_one_pending_payment_at_a_time(customer, branch):
    invoice = sale_invoice(customer, branch)
    url = f"/api/v1/billing/me/invoices/{invoice.id}/checkout/"
    data(customer.client.post(url, {"return_path": "/ar/x"}, format="json"))
    assert customer.client.post(url, {"return_path": "/ar/x"}, format="json").status_code == 409


def test_branch_payment_and_partial(customer, branch, accountant):
    invoice = sale_invoice(customer, branch)
    url = f"/api/v1/billing/invoices/{invoice.id}/payments/"
    assert accountant.client.post(url, {"amount": "5000", "method": "bank_transfer"}, format="json").status_code == 422
    data(accountant.client.post(url, {"amount": "5000", "method": "cash"}, format="json"))
    detail = data(accountant.client.get(f"/api/v1/billing/invoices/{invoice.id}/"))
    assert detail["status"] == "partially_paid" and detail["balance"] == "14500.00"
    too_much = accountant.client.post(url, {"amount": "15000", "method": "pos_card"}, format="json")
    assert too_much.status_code == 422
    assert accountant.client.post(url, {"amount": "100", "method": "online_card"}, format="json").status_code == 422
    cash = data(accountant.client.get(f"/api/v1/billing/reports/daily-cash/?day={timezone.localdate()}"))
    assert cash == [{"branch_id": branch, "method": "cash", "received": "5000.00", "refunded": "0.00", "net": "5000.00"}]


def test_roles_on_billing(customer, branch, make_staff):
    invoice = sale_invoice(customer, branch)
    rental_manager = make_staff("rental_manager")
    sales_manager = make_staff("sales_manager")
    agent = make_staff("sales_agent", branch)
    assert rental_manager.client.get(f"/api/v1/billing/invoices/{invoice.id}/").status_code == 404  # sale invoice
    assert sales_manager.client.get(f"/api/v1/billing/invoices/{invoice.id}/").status_code == 200
    assert sales_manager.client.post(f"/api/v1/billing/invoices/{invoice.id}/payments/",
                                     {"amount": "1", "method": "cash"}, format="json").status_code == 403
    assert agent.client.get("/api/v1/billing/invoices/").status_code == 403
    assert customer.client.get("/api/v1/billing/invoices/").status_code == 403


def test_refund_adds_a_credit_note(customer, branch, accountant):
    invoice = sale_invoice(customer, branch)
    payment = data(accountant.client.post(f"/api/v1/billing/invoices/{invoice.id}/payments/",
                                          {"amount": "19500", "method": "cash"}, format="json"))
    no_reason = accountant.client.post(f"/api/v1/billing/payments/{payment['id']}/refund/",
                                       {"amount": "500", "reason": ""}, format="json")
    assert no_reason.status_code == 400
    data(accountant.client.post(f"/api/v1/billing/payments/{payment['id']}/refund/",
                                {"amount": "500", "reason": "Goodwill after a delay"}, format="json"))
    detail = data(accountant.client.get(f"/api/v1/billing/invoices/{invoice.id}/"))
    assert detail["total"] == "19000.00" and detail["status"] == "paid" and detail["lines"][-1]["kind"] == "credit_note"
    over = accountant.client.post(f"/api/v1/billing/payments/{payment['id']}/refund/",
                                  {"amount": "19001", "reason": "x"}, format="json")
    assert over.status_code == 422
    data(accountant.client.post(f"/api/v1/billing/payments/{payment['id']}/refund/",
                                {"amount": "19000", "reason": "Deal cancelled"}, format="json"))
    assert data(customer.client.get(f"/api/v1/billing/me/invoices/{invoice.id}/"))["status"] == "refunded"


def test_void_only_unpaid(customer, branch, accountant):
    invoice = sale_invoice(customer, branch)
    data(accountant.client.post(f"/api/v1/billing/invoices/{invoice.id}/payments/", {"amount": "100", "method": "cash"},
                                format="json"))
    assert accountant.client.post(f"/api/v1/billing/invoices/{invoice.id}/void/", {"reason": "x"},
                                  format="json").status_code == 422
    second = sale_invoice(customer, branch, key="deal-2")
    assert data(accountant.client.post(f"/api/v1/billing/invoices/{second.id}/void/", {"reason": "Typo"},
                                       format="json"))["status"] == "void"
    rows = {row["code"]: row for row in ledger.trial_balance()}
    assert rows["1100"]["balance"] == Decimal("19400.00")  # only the first invoice minus its payment


def test_installment_plan(customer, branch, accountant):
    plan = installments.create_plan(external_key="deal-7-plan", customer_user_id=customer.user_id, branch_id=branch,
                                    source_type="sale_deal", source_id=7, price=Decimal("20000"),
                                    down_payment=Decimal("5000"), months=12, annual_rate_percent=Decimal("8"))
    rows = plan.installments.all()
    assert plan.financed == Decimal("15000.00") and plan.total_interest == Decimal("1200.00")
    assert sum(i.amount for i in rows) == Decimal("16200.00") and len(rows) == 12
    assert installments.create_plan(external_key="deal-7-plan", customer_user_id=customer.user_id, branch_id=branch,
                                    source_type="sale_deal", source_id=7, price=Decimal("20000"),
                                    down_payment=Decimal("5000"), months=12,
                                    annual_rate_percent=Decimal("8")).id == plan.id
    schedule = data(customer.client.get("/api/v1/billing/me/installment-plans/"))[0]
    assert len(schedule["installments"]) == 12 and schedule["status"] == "active"


def test_installment_terms_are_checked(customer, branch):
    preview = APIClient().post("/api/v1/billing/installment-preview/", {
        "price": "20000", "down_payment": "1000", "months": 12, "annual_rate_percent": "8"}, format="json")
    assert preview.status_code == 422 and "down_payment" in preview.json()["error"]["details"]
    ok = data(APIClient().post("/api/v1/billing/installment-preview/", {
        "price": "10000", "down_payment": "2000", "months": 10, "annual_rate_percent": "0"}, format="json"))
    assert ok["monthly_amount"] == "800.00" and len(ok["installments"]) == 10


def test_late_fee_once_after_grace(customer, branch, settings):
    plan = installments.create_plan(external_key="deal-8-plan", customer_user_id=customer.user_id, branch_id=branch,
                                    source_type="sale_deal", source_id=8, price=Decimal("12000"),
                                    down_payment=Decimal("3000"), months=3, annual_rate_percent=Decimal("0"),
                                    first_due_date=date.today() - timedelta(days=10))
    first = plan.installments.get(number=1)
    assert invoices.mark_overdue() >= 1
    assert installments.apply_late_fees() == 1
    assert installments.apply_late_fees() == 0  # once only
    first.invoice.refresh_from_db()
    assert first.invoice.status == "overdue" and first.invoice.total == Decimal("3060.00")  # 2% of 3000


def test_security_deposit_release_keeps_damage(customer, branch, accountant):
    deposit = deposits.request(external_key="booking-3-deposit", customer_user_id=customer.user_id, branch_id=branch,
                               source_type="rental_booking", source_id=3, amount=Decimal("500"))
    data(accountant.client.post(f"/api/v1/billing/invoices/{deposit.invoice_id}/payments/",
                                {"amount": "500", "method": "pos_card"}, format="json"))
    assert deposits.status(source_type="rental_booking", source_id=3).status == "held"
    with pytest.raises(RuleViolation):
        deposits.release(source_type="rental_booking", source_id=3, keep=Decimal("120"))  # needs a reason
    released = deposits.release(source_type="rental_booking", source_id=3, keep=Decimal("120"), reason="Scratch")
    assert released.status == "released" and released.kept_amount == Decimal("120.00")
    rows = {row["code"]: row for row in ledger.trial_balance()}
    assert rows["2000"]["balance"] == Decimal("0.00") and rows["4200"]["balance"] == Decimal("-120.00")
    assert deposits.release(source_type="rental_booking", source_id=3, keep=Decimal("0")).kept_amount == Decimal("120.00")


def test_payables(customer, branch, accountant):
    payable = payables.create(external_key="purchase-4", kind="vehicle_purchase", payee_user_id=customer.user_id,
                              branch_id=branch, source_type="purchase_contract", source_id=4, amount=Decimal("9000"))
    assert data(accountant.client.get("/api/v1/billing/payables/"))[0]["id"] == payable.id
    assert accountant.client.post(f"/api/v1/billing/payables/{payable.id}/pay/", {"method": "cheque"},
                                  format="json").status_code == 422
    paid = data(accountant.client.post(f"/api/v1/billing/payables/{payable.id}/pay/",
                                       {"method": "cheque", "reference": "CHQ-112"}, format="json"))
    assert paid["status"] == "paid"
    rows = {row["code"]: row for row in ledger.trial_balance()}
    assert rows["1200"]["balance"] == Decimal("9000.00") and rows["2100"]["balance"] == Decimal("0.00")


def test_webhook_rejects_unsigned_notifications(settings):
    settings.BILLING_PAYMENT_GATEWAY = "apps.billing.services.ports.UnconfiguredGateway"
    response = APIClient().post("/api/v1/billing/webhooks/payments/", b"{}", content_type="application/json")
    assert response.status_code == 422


def test_expired_checkout_is_decided(customer, branch):
    invoice = sale_invoice(customer, branch)
    payment = data(customer.client.post(f"/api/v1/billing/me/invoices/{invoice.id}/checkout/",
                                        {"return_path": "/ar/x"}, format="json"))
    Payment.objects.filter(pk=payment["id"]).update(checkout_expires_at=timezone.now() - timedelta(minutes=1))
    assert expire_stale_online_payments() == 1  # the sandbox says it was paid after all
    assert Payment.objects.get(pk=payment["id"]).status == "succeeded"
