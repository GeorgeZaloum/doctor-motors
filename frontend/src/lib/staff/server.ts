/**
 * Server-side reads for the staff workspace. Every read is made as the signed-in staff member (bearer from the
 * session cookie, refreshed by the proxy) and is never cached: the backend decides what each role may see and
 * scopes branch staff to their own branch. A failure returns `ok: false` so a page can show its "cannot load" state.
 */
import { notFound, redirect } from "next/navigation";
import { cache } from "react";

import { BACKEND_URL } from "@/lib/api/client";
import type { Pagination } from "@/lib/api/envelope";
import { isStaff, type Role } from "@/lib/auth/claims";
import { getSession, type Session } from "@/lib/auth/session";

import { allowed, type SectionKey } from "./nav";

export type StaffRole = Exclude<Role, "customer">;

export interface StaffSession extends Session {
  role: StaffRole;
}

/** Guard for every staff page: signed in, a staff role, and (when given) a role allowed in that section. */
export async function requireStaff(locale: string, here: string, section?: SectionKey): Promise<StaffSession> {
  const session = await getSession();
  if (!session) redirect(`/${locale}/login?next=${encodeURIComponent(here)}`);
  if (!isStaff(session)) notFound();
  if (section && !allowed(session.role, section)) redirect(`/${locale}/staff?denied=${section}`);
  return session as StaffSession;
}

export type Read<T> = { ok: true; data: T; pagination: Pagination | null } | { ok: false; status: number };

async function backend<T>(path: string): Promise<Read<T>> {
  const session = await getSession();
  if (!session) return { ok: false, status: 401 };
  try {
    const response = await fetch(`${BACKEND_URL}/api/v1/${path}`, {
      headers: { Authorization: `Bearer ${session.access}`, Accept: "application/json" },
      cache: "no-store",
    });
    const body = (await response.json().catch(() => null)) as { success?: boolean; data?: T; pagination?: Pagination } | null;
    if (!response.ok || body?.success === false) return { ok: false, status: response.status };
    return { ok: true, data: (body?.data ?? body) as T, pagination: body?.pagination ?? null };
  } catch {
    return { ok: false, status: 503 };
  }
}

/** One record or report. */
export async function staffGet<T>(path: string): Promise<T | null> {
  const result = await backend<T>(path);
  return result.ok ? result.data : null;
}

/** Same as staffGet, but a missing record (404) becomes the not-found page. */
export async function staffGetOr404<T>(path: string): Promise<T | null> {
  const result = await backend<T>(path);
  if (!result.ok && result.status === 404) notFound();
  return result.ok ? result.data : null;
}

export type SearchParams = Record<string, string | string[] | undefined>;

/** A query string from the page's search params, keeping only the allowed names (no open pass-through). */
export function pickQuery(search: SearchParams, names: readonly string[], extra: Record<string, string> = {}): string {
  const query = new URLSearchParams();
  for (const name of names) {
    const raw = search[name];
    const value = (Array.isArray(raw) ? raw[0] : raw)?.slice(0, 80);
    if (value) query.set(name, value);
  }
  for (const [name, value] of Object.entries(extra)) query.set(name, value);
  const text = query.toString();
  return text ? `?${text}` : "";
}

export interface ListRead<T> {
  ok: boolean;
  rows: T[];
  pagination: Pagination | null;
}

/** A paginated list: the page's own filters (whitelisted) plus `page`, 20 rows a page. */
export async function staffList<T>(path: string, search: SearchParams, filters: readonly string[] = [], pageSize = 20): Promise<ListRead<T>> {
  const page = String(Math.max(1, Math.min(9999, Number(search.page) || 1)));
  const query = pickQuery(search, filters, { page, page_size: String(pageSize) });
  const result = await backend<T[]>(`${path}${path.includes("?") ? query.replace("?", "&") : query}`);
  if (!result.ok) return { ok: false, rows: [], pagination: null };
  return { ok: true, rows: Array.isArray(result.data) ? result.data : [], pagination: result.pagination };
}

export interface BranchRef {
  id: number;
  code: string;
  name_ar: string;
  name_en: string;
  city_ar: string;
  city_en: string;
  offers_sales?: boolean;
  offers_rentals?: boolean;
}

/** Every active branch (public list), once per request. */
export const branchList = cache(async (): Promise<BranchRef[]> => (await staffGet<BranchRef[]>("branches/")) ?? []);

/** Branch id → localized name. */
export async function branchNames(ar: boolean): Promise<Map<number, string>> {
  return new Map((await branchList()).map((b) => [b.id, ar ? b.name_ar : b.name_en]));
}

interface PersonRef {
  id: number;
  full_name: string;
  email: string;
}

const customerOne = cache(async (id: number) => staffGet<PersonRef>(`customers/${id}/`));

/** Customer id → name for the ids a page shows (staff who may read customers only; others get an empty map). */
export async function customerNames(ids: (number | null | undefined)[], may: boolean): Promise<Map<number, string>> {
  if (!may) return new Map();
  const unique = [...new Set(ids.filter((id): id is number => typeof id === "number"))].slice(0, 60);
  const rows = await Promise.all(unique.map((id) => customerOne(id)));
  return new Map(rows.filter((row): row is PersonRef => !!row).map((row) => [row.id, row.full_name || row.email]));
}

interface VehicleRef {
  id: number;
  stock_number: string;
  year: number;
  make: { name_ar: string; name_en: string };
  model: { name_ar: string; name_en: string };
  cover_photo: string | null;
}

const vehicleOne = cache(async (id: number) => staffGet<VehicleRef>(`catalog/vehicles/${id}/`));

export interface CarName {
  title: string;
  stock: string;
  cover: string | null;
}

/** Vehicle id → "Make Model Year" + stock number, for the ids a page shows. */
export async function carNames(ids: (number | null | undefined)[], ar: boolean): Promise<Map<number, CarName>> {
  const unique = [...new Set(ids.filter((id): id is number => typeof id === "number"))].slice(0, 60);
  const rows = await Promise.all(unique.map((id) => vehicleOne(id)));
  return new Map(
    rows
      .filter((row): row is VehicleRef => !!row)
      .map((v) => [
        v.id,
        {
          title: `${ar ? v.make.name_ar : v.make.name_en} ${ar ? v.model.name_ar : v.model.name_en} ${v.year}`,
          stock: v.stock_number,
          cover: v.cover_photo,
        },
      ]),
  );
}

interface StaffRef {
  user_id: number;
  full_name: string;
  email: string;
  role: string;
  branch_id: number | null;
}

/** The staff directory (system admin only; everyone else gets an empty list). */
export const staffDirectory = cache(async (may: boolean): Promise<StaffRef[]> => {
  if (!may) return [];
  return (await staffGet<StaffRef[]>("staff/?page_size=100")) ?? [];
});

/** Options for a select: id → label. */
export const asOptions = <T,>(rows: T[], value: (row: T) => number | string, label: (row: T) => string) =>
  rows.map((row) => ({ value: String(value(row)), label: label(row) }));
