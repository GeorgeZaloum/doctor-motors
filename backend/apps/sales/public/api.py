from datetime import date

from ..services import summary


def sales_summary(*, since: date, until: date, branch_id: int | None = None) -> dict[str, object]:
    """Leads (and conversion), test drives, open and paid deals, sales amount, discounts, top agents."""
    return summary.sales(since=since, until=until, branch_id=branch_id)
