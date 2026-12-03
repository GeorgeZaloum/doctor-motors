from datetime import date

from ..services import summary


def rental_summary(*, since: date, until: date, branch_id: int | None = None) -> dict[str, object]:
    """Bookings, revenue, fleet utilisation %, fleet size, cars out now, cancellations and no-shows."""
    return summary.rentals(since=since, until=until, branch_id=branch_id)
