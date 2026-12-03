# Doctor Motors

Car sales, purchase and rental platform for **Doctor Motors (دكتور موتورز)** - one company, many identical
branches. Arabic and English.

![Doctor Motors home page](docs/images/home.png)

A Django modular-monolith **backend** and a Next.js **website** with an interactive 3D showroom car.

## What it does
- **Showroom** with rich, bilingual car specifications and the **Doctor Check** (91-point inspection, score and
  grade, publicly verifiable report code).
- **Sales**: leads, test drives, refundable reservations, deals with negotiated prices, manager approval under
  the floor price, bilingual contracts signed by the customer, handover checklist, agent commissions.
- **Buying cars from people**: instant valuation, appraisal appointment, binding offers, trade-in credits.
- **Rentals**: rate cards (daily / weekly / monthly), seasons, extras, one-way returns, deposits, check-out and
  check-in with automatic charges (km, late hours, fuel, damage).
- **Offers**: campaigns, coupons, loyalty points, referrals - one price engine, never below the floor price.
- **Billing**: invoices, Stripe Checkout (test mode) and branch payments, refunds, in-house installments with
  reminders and late fees, double-entry ledger - nothing is ever deleted (full payment archive).
- **Notifications** (in-app, email, WhatsApp) in the person's language, and **dashboards** per role and branch.
- **Roles**: system admin, sales manager, rental manager, accountant, sales agent, rental agent, inspector,
  customer. The system admin sees all business data but never anyone's account security (passwords, sessions,
  two-step secrets) and cannot edit another person's profile or act as them.

Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Capacity and scaling: [docs/CAPACITY.md](docs/CAPACITY.md).
API documentation: `/api/docs/` on a running server.

## Run locally (Windows)
Requirements: Python 3.12, PostgreSQL.

```powershell
cd backend
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env      # then fill in DB_* and a DJANGO_SECRET_KEY
```

Create the database (once), as a PostgreSQL user that may create databases:

```sql
CREATE DATABASE doctor_motors ENCODING 'UTF8';
```

Then, from the repository root:

| Command | What it does |
|---|---|
| `run.bat` | development: migrate, start the backend (:8010), the periodic jobs and the website (:3010), wait until both answer, open the site in Microsoft Edge |
| `run.bat --demo` | the same, loading the small demo data first |
| `run.bat --realistic` | the same, after **replacing the whole database** with the realistic data below |
| `run-prod.bat` | the same with the production build (built once, about a minute): fast first load, as visitors see it |
| `stop.bat` | stop everything either launcher started |

### Demo accounts (DEBUG only)
Password for all: `Demo-Motors-2026!`

| Email | Role |
|---|---|
| admin@doctor-motors.demo | system admin |
| sales.manager@doctor-motors.demo | sales manager |
| rental.manager@doctor-motors.demo | rental manager |
| accountant@doctor-motors.demo | accountant |
| sales.agent@doctor-motors.demo | sales agent (Damascus) |
| rental.agent@doctor-motors.demo | rental agent (Damascus) |
| inspector@doctor-motors.demo | inspector (Damascus) |
| sami@doctor-motors.demo | customer (Arabic, license verified) |
| lina@doctor-motors.demo | customer (English) |

### Realistic data (DEBUG only)
Five months of a believable company: 6 branches (Damascus ×2, Aleppo, Homs, Latakia, Tartus), 14 staff,
28 customers, 50 cars for sale and 18 rental cars with real photos, sales with test drives, deposits, contracts,
installments and handovers, about 250 rentals, cars bought from people, offers, coupons and the home-page cards —
plus open work for today (new leads, deals waiting for a signature or approval, cars out on rent, sell requests).

```bat
cd backend
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -I tools\demo\fetch_photos.py
.venv\Scripts\python -m tools.demo.seed_realistic --reset
```
`fetch_photos.py` downloads about 45 MB of freely licensed photos from Wikimedia Commons once (authors and licences in
`tools/demo/photos/CREDITS.md`); `photo_tags.json` says which car colour each photo shows, so a listing keeps one
colour. `--reset` empties the database and uploaded files first. Same accounts and password as above (plus more
staff and customers, listed at the end of the run). In development `/ar/demo` signs in as any of them with one click.

The first real system admin is created on the server: `python manage.py create_system_admin --email you@example.com`.

### Payments
With `STRIPE_SECRET_KEY` (a `sk_test_...` key) customers pay on Stripe's own page; card data never reaches this
system. To receive Stripe's notifications locally: `python manage.py stripe_listen --port 8010` (needs the Stripe CLI).
Without a key, development uses a sandbox where every payment succeeds; production without a key refuses online
payment.

## Deploying (Linux / Docker)
The server runs the Docker image in `backend/Dockerfile` with `docker-compose.yml` (gunicorn, the jobs process,
PostgreSQL, nginx). Steps, health endpoints, logs, backups and restore: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).
CI (`.github/workflows/backend.yml`) runs lint, a dependency audit, both checkers, `check --deploy`, the
migration check and the tests on Linux for every push.

## Tests and architecture check
```powershell
cd backend
.venv\Scripts\python -m pytest
.venv\Scripts\python tools\architecture\check_boundaries.py .
```
The test run includes the architecture test (100/100 required) and a runtime guard that fails any query a module
makes on another module's tables.

## Licence
All rights reserved - see [LICENSE](LICENSE). The code is public to be read, not to be copied, used or
redistributed without written permission. Third-party assets keep their own licences ([frontend/CREDITS.md](frontend/CREDITS.md)).
