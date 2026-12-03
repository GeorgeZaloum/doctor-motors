/**
 * The rental search in the URL: /rent?branch=1&from=2026-12-01T10:00&to=2026-12-04T10:00&return=2.
 * Every value is checked here before it reaches the backend; anything malformed is dropped.
 * Times are branch-local wall clock (see lib/branch-time.ts).
 */
import { RENTAL_MAX_DAYS } from "./business";

export interface RentQuery {
  branch: number;
  returnBranch: number;
  from: string; // YYYY-MM-DDTHH:MM
  to: string;
}

const STAMP = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/;
const id = (value: unknown) => (typeof value === "string" && /^\d{1,6}$/.test(value) ? Number(value) : null);
const stamp = (value: unknown) => (typeof value === "string" && STAMP.test(value) && !Number.isNaN(Date.parse(`${value}:00Z`)) ? value : null);

type Raw = Record<string, string | string[] | undefined>;
const one = (raw: Raw, key: string) => (Array.isArray(raw[key]) ? raw[key][0] : raw[key]);

export function parseRentQuery(raw: Raw, branchIds: number[]): RentQuery | null {
  const branch = id(one(raw, "branch"));
  const from = stamp(one(raw, "from"));
  const to = stamp(one(raw, "to"));
  const returnBranch = id(one(raw, "return")) ?? branch;
  if (!branch || !from || !to || !returnBranch) return null;
  if (!branchIds.includes(branch) || !branchIds.includes(returnBranch)) return null;
  const days = rentalDays(from, to);
  if (days < 1 || days > RENTAL_MAX_DAYS) return null;
  return { branch, returnBranch, from, to };
}

/** Whole days billed: every started 24 hours counts (at least one). */
export function rentalDays(from: string, to: string): number {
  const ms = Date.parse(`${to}:00Z`) - Date.parse(`${from}:00Z`);
  if (!(ms > 0)) return 0;
  return Math.max(1, Math.ceil(ms / 86_400_000));
}

/** The per-day price tier the backend applies for a rental of `days`. */
export function dailyFor(days: number, rates: { daily: string; weekly_daily: string; monthly_daily: string }): number {
  if (days >= 30) return Number(rates.monthly_daily);
  if (days >= 7) return Number(rates.weekly_daily);
  return Number(rates.daily);
}

export const rentSearch = (query: RentQuery) =>
  new URLSearchParams({ branch: String(query.branch), return: String(query.returnBranch), from: query.from, to: query.to });

/** The kinds of car a renter thinks in (quick filter chips). */
export const RENT_KINDS = ["small", "sedan", "suv", "seven", "pickup"] as const;
export type RentKind = (typeof RENT_KINDS)[number];

export function matchesKind(kind: RentKind, car: { body_type: string; seats?: number | null }): boolean {
  switch (kind) {
    case "small":
      return car.body_type === "hatchback";
    case "sedan":
      return car.body_type === "sedan";
    case "suv":
      return ["suv", "crossover"].includes(car.body_type);
    case "seven":
      return (car.seats ?? 0) >= 7;
    case "pickup":
      return car.body_type === "pickup";
  }
}

/**
 * What the rent page shows: a stay (pickup and return, branch-local), and optional filters - the city's
 * branch, the kind of car, automatic only, cheapest or dearest first. Malformed values are dropped.
 */
export interface RentBrowse {
  from: string;
  to: string;
  branch: number | null;
  kind: RentKind | null;
  auto: boolean;
  sort: "price" | "price_desc";
  all: boolean;
}

export function parseRentBrowse(raw: Raw, branchIds: number[]): RentBrowse | null {
  const from = stamp(one(raw, "from"));
  const to = stamp(one(raw, "to"));
  if (!from || !to) return null;
  const days = rentalDays(from, to);
  if (days < 1 || days > RENTAL_MAX_DAYS) return null;
  const branch = id(one(raw, "branch"));
  const kind = one(raw, "kind");
  return {
    from,
    to,
    branch: branch && branchIds.includes(branch) ? branch : null,
    kind: (RENT_KINDS as readonly string[]).includes(kind ?? "") ? (kind as RentKind) : null,
    auto: one(raw, "auto") === "1",
    sort: one(raw, "sort") === "price_desc" ? "price_desc" : "price",
    all: one(raw, "all") === "1",
  };
}

export function rentBrowseHref(browse: RentBrowse, change: Partial<RentBrowse> = {}): string {
  const next = { ...browse, ...change };
  const query = new URLSearchParams({ from: next.from, to: next.to });
  if (next.branch) query.set("branch", String(next.branch));
  if (next.kind) query.set("kind", next.kind);
  if (next.auto) query.set("auto", "1");
  if (next.sort !== "price") query.set("sort", next.sort);
  if (next.all) query.set("all", "1");
  return `/rent?${query}`;
}
