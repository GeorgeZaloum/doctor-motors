# Doctor Motors — Architecture

Backend for **Doctor Motors** (دكتور موتورز): one company with many identical branches that sells cars, buys cars
from people (direct purchase and trade-in), rents cars, takes payments and runs offers. Arabic and English.

## Style
A **modular monolith**: one Django application built from independent business modules.

- Each module owns its own tables; no ORM relation (`ForeignKey`, `OneToOne`, `ManyToMany`) crosses a module
  boundary — other entities are referenced by plain indexed `*_id` columns, checked with their owner at write time.
- No foreign key to the user model outside `identity` (`user_id` integers everywhere else).
- Modules talk only through `apps/<module>/public/` (`api.py`, `dtos.py`, `events.py`), in process. Public
  functions are keyword-only, typed, and return frozen DTOs or primitives.
- Thin REST views (`apps/<module>/rest/`): validate, call one service, respond. Rules live in `services/`.
- `shared/` is a generic kernel: no module imports, no business rules, no tables (role *names*, money helpers,
  image sanitising, the response envelope, throttles, the in-process event bus).
- Data isolation: level 1 (separate app-prefixed tables in one PostgreSQL database), enforced by
  `tools/architecture/test_architecture.py` (static checker, 100/100 required) and `query_guard.py` (every query
  in the test suite must stay inside the module that issued it).

## Stack
Python 3.12 · Django 5.2 LTS · Django REST Framework · simplejwt · PostgreSQL · drf-spectacular · pytest ·
Stripe Checkout · Twilio (WhatsApp).

## Modules
| Module | Owns | Responsible for | Depends on (how) |
|---|---|---|---|
| `messaging` | OutboxMessage, OutboxDelivery | delivering durable events to their subscribers at least once | — |
| `audit` | AuditEntry | the trail of staff writes | — (called by the composition root's middleware) |
| `branches` | Branch, OpeningHours, Holiday | where the company operates and when each branch is open | — |
| `identity` | User, StaffAssignment, OneTimeLink, MfaDevice, LoginEvent, CustomerProfile, CustomerDocument | who a person is and which staff role they hold where | branches (call) |
| `catalog` | Make, CarModel, Feature, Vehicle, VehiclePhoto, VehicleStatusChange, PriceChange, VehicleTransfer, DoctorCheckReport, CheckItemResult | which cars the company has, their condition and where they are | branches (call) |
| `promotions` | Campaign, DiscountRule, Coupon, CouponRedemption, LoyaltyAccount, LoyaltyEntry, Referral, ReferralClaim | which price reductions and rewards apply | catalog, branches, identity (call) |
| `billing` | NumberSequence, Invoice, InvoiceLine, Payment, Refund, InstallmentPlan, Installment, SecurityDeposit, Payable, LedgerAccount, JournalEntry, JournalLine | what is owed, paid, refunded and booked | identity, branches, messaging (call) |
| `acquisitions` | SellRequest, SellRequestPhoto, Appraisal, PurchaseOffer, TradeInCredit, ValuationBase | buying cars from people | catalog, branches, billing (call) |
| `sales` | Lead, TestDrive, Reservation, Deal, WishlistItem, SavedSearch | selling a car from first interest to handover | catalog, promotions, acquisitions, billing, identity, branches (call); billing (durable event `InvoicePaid`); catalog (event `VehiclePriceDropped`) |
| `rentals` | RentalRate, Season, Extra, Booking, ConditionReport, ConditionPhoto, RentalCharge | renting a car from booking to return | catalog, promotions, billing, identity, branches (call); billing (durable event `InvoicePaid`) |
| `notifications` | Notification, Preference, OutboundMessage | delivering bilingual in-app, email and WhatsApp messages | billing, sales, rentals, acquisitions (events); identity (call) |
| `insights` | — | dashboards per role and branch | sales, rentals, billing, catalog, acquisitions (call: one summary each) |
| `storefront` | ShowcaseSlot | the six home-page offers the management picks, swaps and hides | catalog (call: listed cards), promotions (call: campaigns, price quote) |

```
insights ───────► sales, rentals, billing, catalog, acquisitions        (read)
storefront ─────► catalog, promotions                                 (read)
notifications ──► events of billing, sales, rentals, acquisitions       (subscribe)
sales ──► acquisitions ──► billing ──► identity ──► branches
  │   └─► promotions ──► catalog ──► branches
  └─► catalog, billing (InvoicePaid)
rentals ──► catalog, promotions, billing (InvoicePaid)
billing / sales / rentals ──► messaging (durable events)
```

## Direction rules
- **Money is never lost in an event.** Calls into `billing` happen inside the caller's transaction; billing never
  imports a flow module (invoices carry `source_type` + `source_id`). A full payment publishes `InvoicePaid`
  through the outbox (`messaging`); sales and rentals react idempotently, and a reconcile job catches up anything
  missed.
- **A car has one holder.** Catalog's `hold_key` ties a reserved, sold or rented car to the flow that took it;
  only that holder moves it on.
- `promotions` knows no flow: callers pass the car's attributes and a floor; the one price engine applies.
- Notification events are lossy (after commit, isolated handlers); each handler is idempotent by a dedup key.
- Staff write requests are recorded by an audit middleware in the composition root (no request bodies).

## Security
Email verification before sign-in; tokens stamped with password + generation + role + branch (any change ends
every session); optional TOTP two-step sign-in with recovery codes; throttles on every unauthenticated endpoint and
per account; answers that never reveal whether an email exists; 404 (never 403) for other people's or other
branches' records; images re-encoded (metadata and hidden payloads dropped) and ID documents in private storage;
Stripe hosted checkout (no card data here), signed webhooks, no open redirects, production refuses the sandbox.
