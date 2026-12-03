"""The sale contract: prepared by the agent (prices frozen, offers recorded), signed by the customer from their
own account. Signing issues the invoice (or the installment plan): nothing is billed before the signature."""
import hashlib
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.billing.public import LineInput, check_installment_terms, create_installment_plan, issue_invoice
from apps.identity.public import get_user
from apps.promotions.public import apply_offers
from shared.context import RequestContext
from shared.events import publish
from shared.exceptions import RuleViolation
from shared.money import ZERO

from ..models import Deal, DealStatus as S, PaymentType
from ..public.events import ContractReadyToSign
from . import stock
from .deals import apply_quote, floor_for, locked, needs_approval, own, purchase_of

TRADE_IN_FIELDS = ("vin", "body_type", "drivetrain")


def _check_ready(deal: Deal) -> None:
    if deal.status != S.DRAFT:
        raise RuleViolation("Only a draft deal gets a contract.")
    if needs_approval(deal):
        raise RuleViolation("The price is under the floor: ask a sales manager to approve it first.")
    if deal.trade_in_credit_id and not all(deal.trade_in_car.get(name) for name in TRADE_IN_FIELDS):
        raise RuleViolation("Give the traded car's VIN, body type and drivetrain.")
    if deal.payment_type == PaymentType.INSTALLMENTS:
        if deal.down_payment is None or not deal.months or deal.annual_rate_percent is None:
            raise RuleViolation("Set the down payment, months and rate of the installment plan.")
        check_installment_terms(price=deal.final_amount, down_payment=deal.down_payment, months=deal.months,
                                annual_rate_percent=deal.annual_rate_percent)


def _texts(deal: Deal) -> tuple[str, str]:
    vehicle = stock.car(deal.vehicle_id)
    customer = get_user(user_id=deal.customer_user_id)
    cur = settings.CURRENCY
    lines_ar = "\n".join(f"- {l['label_ar']}: -{l['amount']} {cur}" for l in deal.discount_lines)
    lines_en = "\n".join(f"- {l['label_en']}: -{l['amount']} {cur}" for l in deal.discount_lines)
    plan_ar = plan_en = ""
    if deal.payment_type == PaymentType.INSTALLMENTS:
        plan_ar = f"\nالدفع بالتقسيط: دفعة أولى {deal.down_payment} {cur} ثم {deal.months} قسطاً بفائدة سنوية {deal.annual_rate_percent}%."
        plan_en = (f"\nPaid in installments: {deal.down_payment} {cur} down, then {deal.months} monthly installments "
                   f"at {deal.annual_rate_percent}% a year.")
    ar = (f"عقد بيع سيارة - دكتور موتورز - صفقة رقم {deal.id}\nالمشتري: {customer.full_name}\n"
          f"السيارة: {vehicle.title_ar} (رقم المخزون {vehicle.stock_number}، الشاصي ...{vehicle.vin_tail})\n"
          f"السعر المتفق عليه: {deal.agreed_price} {cur}\n{lines_ar}\n"
          f"رصيد الاستبدال: -{deal.trade_in_amount} {cur}\nالعربون المدفوع: -{deal.deposit_credit} {cur}\n"
          f"المبلغ النهائي: {deal.final_amount} {cur}{plan_ar}\n"
          "تنتقل ملكية السيارة عند استلام كامل المبلغ (أو الدفعة الأولى في حالة التقسيط) وتسليم السيارة.")
    en = (f"Car sale contract - Doctor Motors - deal {deal.id}\nBuyer: {customer.full_name}\n"
          f"Car: {vehicle.title_en} (stock {vehicle.stock_number}, VIN ...{vehicle.vin_tail})\n"
          f"Agreed price: {deal.agreed_price} {cur}\n{lines_en}\n"
          f"Trade-in credit: -{deal.trade_in_amount} {cur}\nDeposit paid: -{deal.deposit_credit} {cur}\n"
          f"Final amount: {deal.final_amount} {cur}{plan_en}\n"
          "Ownership passes when the full amount (or, with installments, the down payment) is received and the car "
          "is handed over.")
    return ar, en


@transaction.atomic
def prepare(*, actor: RequestContext, deal_id: int) -> Deal:
    deal = locked(actor, deal_id)
    _check_ready(deal)
    result = apply_offers(purchase=purchase_of(deal, floor=floor_for(deal)), source_type="sale_deal",
                          source_id=deal.id, coupon_code=deal.coupon_code, loyalty_points=deal.loyalty_points)
    apply_quote(deal, result)
    _check_ready(deal)  # the final amount may have moved with the recorded offers
    deal.contract_ar, deal.contract_en = _texts(deal)
    deal.contract_sha256 = hashlib.sha256(f"{deal.contract_ar}\n---\n{deal.contract_en}".encode()).hexdigest()
    deal.status = S.AWAITING_SIGNATURE
    deal.save()
    publish(ContractReadyToSign(deal_id=deal.id, customer_user_id=deal.customer_user_id,
                                final_amount=deal.final_amount))
    return deal


def _sale_lines(deal: Deal) -> list[LineInput]:
    vehicle = stock.car(deal.vehicle_id)
    lines = [LineInput("vehicle", vehicle.title_ar, vehicle.title_en, deal.agreed_price)]
    lines += [LineInput("discount", l["label_ar"], l["label_en"], -Decimal(l["amount"])) for l in deal.discount_lines]
    if deal.trade_in_amount > ZERO:
        lines.append(LineInput("trade_in_credit", "رصيد الاستبدال", "Trade-in credit", -deal.trade_in_amount))
    if deal.deposit_credit > ZERO:
        lines.append(LineInput("deposit_credit", "العربون المدفوع", "Deposit already paid", -deal.deposit_credit))
    return lines


@transaction.atomic
def sign(*, customer_user_id: int, deal_id: int, contract_sha256: str, ip: str | None = None) -> Deal:
    """The customer signs exactly the text they were shown (its hash must match)."""
    deal = own(customer_user_id=customer_user_id, deal_id=deal_id, for_update=True)
    if deal.status != S.AWAITING_SIGNATURE:
        raise RuleViolation("This contract is not waiting for a signature.")
    if contract_sha256 != deal.contract_sha256:
        raise RuleViolation("The contract changed since you read it. Read it again.")
    common = {"customer_user_id": deal.customer_user_id, "branch_id": deal.branch_id, "source_type": "sale_deal",
              "source_id": deal.id}
    if deal.payment_type == PaymentType.FULL:
        deal.invoice_id = issue_invoice(external_key=f"deal-{deal.id}", kind="sale", lines=_sale_lines(deal),
                                        **common).id
    else:
        plan = create_installment_plan(external_key=f"deal-{deal.id}-plan", price=deal.final_amount,
                                       down_payment=deal.down_payment, months=deal.months,
                                       annual_rate_percent=deal.annual_rate_percent, **common)
        deal.plan_id, deal.invoice_id = plan.id, plan.down_payment_invoice_id
    deal.status, deal.signed_at, deal.sign_ip = S.AWAITING_PAYMENT, timezone.now(), (ip or "")[:64]
    deal.save()
    return deal
