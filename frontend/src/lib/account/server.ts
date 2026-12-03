/**
 * Server-side reads for the signed-in pages. Each read is made as the person (bearer from the session
 * cookie, already refreshed by the proxy) and never cached. A failure returns null so a page can render
 * its "cannot load" state instead of crashing.
 */
import { backendGet, getSession } from "@/lib/auth/session";
import type { Pagination } from "@/lib/api/envelope";
import { getVehicle } from "@/lib/public-api";

export async function accountRead<T>(path: string): Promise<T | null> {
  const session = await getSession();
  if (!session) return null;
  const result = await backendGet<T>(`/api/v1/${path}`, session);
  return result.ok ? result.data : null;
}

/** How many rows an account list shows per page. */
export const ACCOUNT_PAGE_SIZE = 20;

export interface AccountList<T> {
  rows: T[];
  pagination: Pagination | null;
}

/**
 * One page of a list the backend paginates (`?page=` from the URL, ACCOUNT_PAGE_SIZE rows). Null when it cannot
 * be read, like accountRead.
 */
export async function accountList<T>(path: string, page = 1, pageSize = ACCOUNT_PAGE_SIZE): Promise<AccountList<T> | null> {
  const session = await getSession();
  if (!session) return null;
  const join = path.includes("?") ? "&" : "?";
  const result = await backendGet<T[]>(`/api/v1/${path}${join}page=${page}&page_size=${pageSize}`, session);
  if (!result.ok) return null;
  return { rows: Array.isArray(result.data) ? result.data : [], pagination: result.pagination ?? null };
}

/** The invoices a page of records points at - only those, in one request (billing `?ids=`). */
export async function accountInvoices<T extends { id: number }>(ids: (number | null | undefined)[]): Promise<Map<number, T>> {
  const wanted = [...new Set(ids.filter((id): id is number => typeof id === "number" && id > 0))].slice(0, 100);
  if (!wanted.length) return new Map();
  const found = await accountRead<T[]>(`billing/me/invoices/?ids=${wanted.join(",")}&page_size=100`);
  return new Map((found ?? []).map((row) => [row.id, row]));
}

export interface CarRef {
  id: number;
  title: string;
  year: number | null;
  cover: string | null;
  /** False when the car left the showroom (sold): the name is then a plain label, not a link. */
  listed: boolean;
}

/** Names and photos of the cars a list mentions, from the public showroom (cached there). */
export async function carRefs(ids: number[], ar: boolean): Promise<Map<number, CarRef>> {
  const unique = [...new Set(ids)].slice(0, 40);
  const rows = await Promise.all(
    unique.map(async (id): Promise<CarRef> => {
      const found = await getVehicle(id);
      if (found.state !== "ok") return { id, title: "", year: null, cover: null, listed: false };
      const v = found.vehicle;
      return {
        id,
        title: `${ar ? v.make.name_ar : v.make.name_en} ${ar ? v.model.name_ar : v.model.name_en}`,
        year: v.year,
        cover: v.cover_photo ?? v.photos[0]?.url ?? null,
        listed: true,
      };
    }),
  );
  return new Map(rows.map((row) => [row.id, row]));
}

/** The moment this request is rendered (server components render once per request). */
export const renderedAt = () => Date.now();
