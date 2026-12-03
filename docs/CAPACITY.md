# Doctor Motors — capacity and scaling estimate

How many people the system can serve, and what server is needed for a given size. The numbers come from a load
test that was actually run (December 2026); the larger sizes are estimates calculated from it, not measurements.

## What was measured

The backend ran with production settings on a single laptop (20 logical CPUs, 16 GB RAM, Windows,
PostgreSQL with default settings). The load generator ran on the same machine and took part of its CPU, so a
real server of the same size does somewhat better.

Simulated people behaved like real ones: 65% visitors (offers, showroom with filters, car pages, rental fleet),
25% signed-in customers (their rentals, invoices, payments, notifications, wishlist) and 10% staff (their work
lists). Each made one action every 3–10 seconds without stopping. That is much busier than a real user.

| Simultaneous busy people | Requests / second | 95% of answers within | Errors |
|---|---|---|---|
| 1,000 | 306 | 0.04 s | 0 |
| **1,500** | **453** | **0.13 s** | **0** |
| 2,000 | 518 | 1.2 s | 0 |
| 3,000 | 512 | 3.1 s | 0 |
| 2,000 with Redis cache | 601 | 0.18 s | 0 |

More than 430,000 requests in total, **0 failures**.

## What it means in real users

A real user online reads, scrolls and looks at photos; on average they cause about **one request every
30 seconds**. So **1,000 users online ≈ 33 requests per second**.

| On one machine of this size | Requests / second | Users online |
|---|---|---|
| Comfortable (fast answers) | 450 – 600 | **≈ 13,000 – 18,000** |
| Upper limit before answers slow down | 520 – 620 | ≈ 16,000 – 19,000 |
| Estimated point where requests start timing out | ≈ 1,500 – 2,000 | — |

**Past the limit the system does not crash:** requests wait in line and answers get slower. In the test, double
the load meant answers in about 3 seconds, still with no errors.

## Scaling to more users

The application keeps no state in its server processes, so capacity grows by running more identical copies of
it behind the load balancer. The shared parts are the PostgreSQL database and the Redis cache. Below, one
"application server" means about 8 CPU cores and 16 GB RAM, about 500–600 requests per second.

| Users online | Requests / second needed | Application servers (with peak headroom) | Database | Expected |
|---|---|---|---|---|
| 10,000 | ≈ 330 | 1 | same or separate server | yes |
| 20,000 | ≈ 670 | 2 | one standard server | yes |
| 40,000 | ≈ 1,330 | 3 – 4 | one strong server + PgBouncer | yes |
| 50,000 | ≈ 1,670 | 4 – 5 | one strong server + PgBouncer | yes |
| 100,000 | ≈ 3,330 | 8 – 10 | primary + read replica, CDN for photos | yes, after tuning and a load test on the real servers |

Redis is recommended at every size above 10,000 (it is already supported: set `REDIS_URL`).

## Why it scales

- **No state in the process:** any copy of the application can answer any request, so adding copies adds capacity
  almost linearly.
- **The website caches public pages:** offers, showroom and branch pages are cached for 1–5 minutes, so real
  visitor traffic puts less load on the backend than this test, which called it directly.
- **Lists are paged and indexed:** no screen loads unlimited data.
- **The database is the only shared limit at large sizes,** and the remedies are standard: connection pooling
  (PgBouncer), read replicas, more memory.

## Sign-in

About 22 sign-ins per second per server (password checking is deliberately slow for security), that is about
1,300 a minute. A morning rush waits a few seconds; nothing fails.

## Limits of this estimate

- The large sizes are calculated, not measured. The further from the measured numbers, the less precise:
  100,000 users should be confirmed with a load test on the chosen servers before launch.
- The website's own server (page rendering) was not part of the load test; at large sizes it needs its own
  copies too, scaled the same way.
- "One request every 30 seconds" is a typical figure for this kind of site; a much more active audience needs
  proportionally more servers.
