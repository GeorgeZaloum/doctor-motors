from datetime import date
from decimal import Decimal

from shared.exceptions import NotFound

from ..services import purchase, summary
from .dtos import TradeInCreditDTO


def get_usable_trade_in_credit(*, credit_id: int, customer_user_id: int) -> TradeInCreditDTO:
    """An available, unexpired credit of this customer. Raises NotFound otherwise."""
    credit = purchase.available_credits(customer_user_id=customer_user_id).filter(pk=credit_id).first()
    if credit is None:
        raise NotFound("Trade-in credit not found.")
    return TradeInCreditDTO(id=credit.id, customer_user_id=credit.customer_user_id, amount=credit.amount,
                            expires_at=credit.expires_at, status=credit.status)


def use_trade_in_credit(*, credit_id: int, customer_user_id: int, source_type: str, source_id: int, by_user_id: int,
                        vin: str, body_type: str, drivetrain: str, engine_capacity_cc: int | None = None,
                        battery_kwh: Decimal | None = None) -> None:
    """The purchase paid by this credit is completed: the traded car enters our stock. Idempotent per source."""
    purchase.use_credit(credit_id=credit_id, customer_user_id=customer_user_id, source_type=source_type,
                        source_id=source_id, by_user_id=by_user_id, vin=vin, body_type=body_type,
                        drivetrain=drivetrain, engine_capacity_cc=engine_capacity_cc, battery_kwh=battery_kwh)


def acquisition_summary(*, since: date, until: date, branch_id: int | None = None) -> dict[str, object]:
    """Cars offered to us (by purpose), offers made and accepted, cars bought, average accepted price."""
    return summary.acquisitions(since=since, until=until, branch_id=branch_id)
