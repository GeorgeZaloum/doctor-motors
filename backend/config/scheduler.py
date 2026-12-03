"""The periodic jobs, in one long-running process:  python -m config.scheduler

Part of the composition root: it only runs the modules' own management commands by name and
knows nothing of their internals. Every job is idempotent, so a missed or repeated run is safe.

    deliver_outbox            every minute   durable events waiting for their subscribers
    send_notifications        every minute   emails and WhatsApp messages waiting to go out
    send_reminders            every hour     installment reminders (once per installment)
    expire_pending_payments   every 5 min    online payments whose checkout page expired
    apply_overdue             every hour     overdue invoices and installment late fees
    expire_offers             every hour     purchase offers and trade-in credits past their time
    sales_jobs                every 5 min    reservations past their time, paid invoices the event missed
    rental_jobs               every 5 min    unpaid bookings, no-shows, paid invoices the event missed

In production run it as its own service next to the web server (a second process of the same image),
exactly one instance. A failing job is logged and retried at its next turn; it never stops the others.
"""
import io
import logging
import os
import sys
import time
from dataclasses import dataclass, field

MINUTE = 60


@dataclass
class Job:
    command: str
    every_seconds: int
    next_run: float = field(default=0.0)


JOBS = [
    Job("deliver_outbox", MINUTE),
    Job("send_notifications", MINUTE),
    Job("send_reminders", 60 * MINUTE),
    Job("expire_pending_payments", 5 * MINUTE),
    Job("apply_overdue", 60 * MINUTE),
    Job("expire_offers", 60 * MINUTE),
    Job("sales_jobs", 5 * MINUTE),
    Job("rental_jobs", 5 * MINUTE),
]

logger = logging.getLogger("scheduler")


def _run(job: Job) -> None:
    from django.core.management import call_command
    from django.db import close_old_connections

    output = io.StringIO()
    close_old_connections()  # a long-lived process must not keep a dead database connection
    try:
        call_command(job.command, stdout=output, stderr=output)
    except Exception:  # noqa: BLE001 - one broken job must not stop the scheduler
        logger.exception("%s failed; retrying at its next turn", job.command)
    else:
        logger.info("%s: %s", job.command, (output.getvalue().strip().splitlines() or ["done"])[-1])
    finally:
        close_old_connections()


def main() -> None:
    # Console emails and logs carry Arabic: never let a narrow console encoding crash a job.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django

    django.setup()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    logger.info("started: %s", ", ".join(f"{job.command} every {job.every_seconds // 60} min" for job in JOBS))
    try:
        while True:
            now = time.monotonic()
            for job in JOBS:
                if now >= job.next_run:
                    job.next_run = now + job.every_seconds
                    _run(job)
            time.sleep(5)
    except KeyboardInterrupt:
        logger.info("stopped")


if __name__ == "__main__":
    main()
