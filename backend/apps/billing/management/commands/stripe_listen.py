import os
import re
import shutil
import subprocess
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

EVENTS = ",".join([
    "checkout.session.completed",
    "checkout.session.async_payment_succeeded",
    "checkout.session.async_payment_failed",
    "checkout.session.expired",
])
# Where `winget install Stripe.StripeCli` puts the program when it is not on PATH yet.
WINGET_PATH = Path(os.environ.get("LOCALAPPDATA", "")) / (
    "Microsoft/WinGet/Packages/Stripe.StripeCli_Microsoft.Winget.Source_8wekyb3d8bbwe/stripe.exe"
)
ENV_FILE = Path(settings.BASE_DIR) / ".env"


class Command(BaseCommand):
    """Local development only: forwards Stripe Test Mode notifications to this server.

    Stripe cannot reach localhost, so the Stripe CLI receives the notifications and posts them to the
    webhook endpoint. Payments are confirmed on the customer's return anyway; this adds the webhook path
    (a customer who closes the tab after paying). The CLI's signing secret is written to `.env` when it
    differs from `STRIPE_WEBHOOK_SECRET`; restart the backend afterwards. No key is printed.
    """

    help = "Forward Stripe Test Mode notifications to the local webhook endpoint (needs the Stripe CLI)."

    def add_arguments(self, parser):
        parser.add_argument("--port", type=int, default=8000, help="Port of the local backend (default 8000).")

    def handle(self, *args, **options):
        stripe_cli = shutil.which("stripe") or (str(WINGET_PATH) if WINGET_PATH.exists() else None)
        if stripe_cli is None:
            raise CommandError("The Stripe CLI is missing. Install it: winget install Stripe.StripeCli")
        if not settings.STRIPE_SECRET_KEY:
            raise CommandError("Set STRIPE_SECRET_KEY (a test key) in backend/.env first.")
        api_key = ["--api-key", settings.STRIPE_SECRET_KEY]

        secret = subprocess.run([stripe_cli, "listen", *api_key, "--print-secret"],
                                capture_output=True, text=True, check=True).stdout.strip()
        if secret.startswith("whsec_") and secret != settings.STRIPE_WEBHOOK_SECRET:
            self._save_secret(secret)
            self.stdout.write(self.style.WARNING(
                "saved    the Stripe CLI signing secret to backend/.env - restart the backend to use it"))

        url = f"localhost:{options['port']}/api/v1/billing/webhooks/payments/"
        self.stdout.write(self.style.SUCCESS(f"forward  Stripe notifications to {url} (Ctrl+C to stop)"))
        subprocess.call([stripe_cli, "listen", *api_key, "--events", EVENTS, "--forward-to", url])

    @staticmethod
    def _save_secret(secret: str) -> None:
        text = ENV_FILE.read_text(encoding="utf-8") if ENV_FILE.exists() else ""
        line = f"STRIPE_WEBHOOK_SECRET={secret}"
        if re.search(r"^STRIPE_WEBHOOK_SECRET=.*$", text, flags=re.M):
            text = re.sub(r"^STRIPE_WEBHOOK_SECRET=.*$", line, text, flags=re.M)
        else:
            text = f"{text.rstrip()}\n{line}\n"
        ENV_FILE.write_text(text, encoding="utf-8")
