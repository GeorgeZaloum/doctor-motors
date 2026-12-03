/**
 * The showroom's filters as they live in the URL. Only these keys ever reach the backend, and each value is
 * checked here first, so a hand-edited link cannot send anything unexpected (the backend validates again).
 */
export const FILTER_KEYS = [
  "search",
  "make_id",
  "model_id",
  "body_type",
  "fuel_type",
  "transmission",
  "condition",
  "branch_id",
  "price_min",
  "price_max",
  "year_min",
  "year_max",
  "mileage_max",
  "score_min",
] as const;
export type FilterKey = (typeof FILTER_KEYS)[number];

export const SORTS = ["newest", "price_asc", "price_desc", "year_desc", "mileage_asc", "score_desc"] as const;
export type Sort = (typeof SORTS)[number];

export const PAGE_SIZE = 12;

const NUMERIC = new Set<FilterKey>(["make_id", "model_id", "branch_id", "price_min", "price_max", "year_min", "year_max", "mileage_max", "score_min"]);
const SLUG = /^[a-z0-9_-]{1,40}$/;

type Raw = Record<string, string | string[] | undefined>;

export interface ShowroomQuery {
  filters: Partial<Record<FilterKey, string>>;
  sort: Sort;
  page: number;
}

export function parseShowroomQuery(raw: Raw): ShowroomQuery {
  const one = (key: string) => {
    const value = raw[key];
    return (Array.isArray(value) ? value[0] : value)?.trim() ?? "";
  };
  const filters: ShowroomQuery["filters"] = {};
  for (const key of FILTER_KEYS) {
    const value = one(key);
    if (!value) continue;
    if (NUMERIC.has(key)) {
      if (/^\d{1,9}$/.test(value)) filters[key] = value;
    } else if (key === "search") {
      filters.search = value.slice(0, 60);
    } else if (SLUG.test(value)) {
      filters[key] = value;
    }
  }
  if (filters.model_id && !filters.make_id) delete filters.model_id;
  const sort = (SORTS as readonly string[]).includes(one("sort")) ? (one("sort") as Sort) : "newest";
  const page = Math.min(500, Math.max(1, Number.parseInt(one("page"), 10) || 1));
  return { filters, sort, page };
}

/** The query string for the backend. */
export function backendQuery({ filters, sort, page }: ShowroomQuery) {
  const query = new URLSearchParams(filters as Record<string, string>);
  query.set("sort", sort);
  query.set("page", String(page));
  query.set("page_size", String(PAGE_SIZE));
  return query;
}

/** The page's own URL for a changed query (page resets unless given). */
export function showroomHref(query: ShowroomQuery, change: Partial<Record<FilterKey | "sort" | "page", string | null>> = {}) {
  const params = new URLSearchParams(query.filters as Record<string, string>);
  if (query.sort !== "newest") params.set("sort", query.sort);
  for (const [key, value] of Object.entries(change)) {
    if (value) params.set(key, value);
    else params.delete(key);
  }
  if (change.make_id !== undefined) params.delete("model_id");
  if (!("page" in change)) params.delete("page");
  if (params.get("sort") === "newest") params.delete("sort");
  if (params.get("page") === "1") params.delete("page");
  const search = params.toString();
  return `/showroom${search ? `?${search}` : ""}`;
}
