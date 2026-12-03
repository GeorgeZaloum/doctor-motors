import "server-only";

import { BACKEND_URL } from "./api/client";
import type { components } from "./api/schema";

export type Branch = components["schemas"]["Branch"];
export type ShowcaseEntry = components["schemas"]["ShowcaseEntry"];
export type VehicleCard = components["schemas"]["VehicleCard"];
export type VehicleDetail = components["schemas"]["VehiclePublic"];
export type DoctorReport = components["schemas"]["PublicReport"];
export type CarModel = components["schemas"]["CarModel"];

/**
 * Public data read by server components straight from the backend, cached and revalidated in the background.
 * A backend that is down never breaks a page: the caller gets `null` and renders without that block.
 */
async function read<T>(path: string, revalidate: number): Promise<T | null> {
  try {
    const response = await fetch(`${BACKEND_URL}/api/v1/${path}`, { next: { revalidate } });
    if (!response.ok) return null;
    const body = (await response.json()) as { data?: T };
    return body.data ?? null;
  } catch {
    return null;
  }
}

export const getBranches = () => read<Branch[]>("branches/?page_size=50", 300);
export const getShowcase = () => read<ShowcaseEntry[]>("storefront/showcase/", 60);

/** What the showroom holds right now: the makes on display and the price range (for the quick search). */
export interface Facets {
  price_min: number | null;
  price_max: number | null;
  year_min?: number | null;
  year_max?: number | null;
  mileage_max?: number | null;
  makes: { id: number; slug: string; name_ar: string; name_en: string }[];
}
export const getFacets = () => read<Facets>("catalog/showroom/facets/", 300);

export interface Option {
  value: string;
  ar: string;
  en: string;
}
export interface CheckCategory {
  code: string;
  ar: string;
  en: string;
  items: unknown[];
}
export interface CatalogOptions {
  body_types: Option[];
  fuel_types: Option[];
  transmissions: Option[];
  drivetrains: Option[];
  conditions: Option[];
  regional_specs: Option[];
  interior_materials: Option[];
  accident_history: Option[];
  paint_condition: Option[];
  feature_categories: Option[];
  doctor_check: CheckCategory[];
}
/** The catalog's vocabularies (labels in both languages) and the Doctor Check categories. */
export const getOptions = () => read<CatalogOptions>("catalog/options/", 3600);

export const getModels = (makeId: number) => read<CarModel[]>(`catalog/makes/${makeId}/models/`, 3600);

export interface Page<T> {
  items: T[];
  count: number;
  page: number;
  pages: number;
}

/** One page of the public showroom. `query` must already be cleaned (see lib/showroom-query.ts). */
export async function getShowroom(query: URLSearchParams): Promise<Page<VehicleCard> | null> {
  try {
    const response = await fetch(`${BACKEND_URL}/api/v1/catalog/showroom/?${query}`, { next: { revalidate: 60 } });
    if (!response.ok) return null;
    const body = (await response.json()) as { data?: VehicleCard[]; pagination?: { count: number; page: number; pages: number } };
    const p = body.pagination;
    return { items: body.data ?? [], count: p?.count ?? 0, page: p?.page ?? 1, pages: p?.pages ?? 1 };
  } catch {
    return null;
  }
}

/** How many cars are listed in the showroom (from the list's pagination). */
export async function getShowroomCount(): Promise<number | null> {
  try {
    const response = await fetch(`${BACKEND_URL}/api/v1/catalog/showroom/?page_size=1`, { next: { revalidate: 300 } });
    if (!response.ok) return null;
    const body = (await response.json()) as { pagination?: { count?: number } };
    return body.pagination?.count ?? null;
  } catch {
    return null;
  }
}

/** A car's public page: `missing` (not listed / sold → 404) is told apart from a backend that is down. */
export type VehicleResult = { state: "ok"; vehicle: VehicleDetail } | { state: "missing" } | { state: "down" };

export async function getVehicle(id: number): Promise<VehicleResult> {
  try {
    const response = await fetch(`${BACKEND_URL}/api/v1/catalog/showroom/${id}/`, { next: { revalidate: 60 } });
    if (response.status === 404) return { state: "missing" };
    if (!response.ok) return { state: "down" };
    const body = (await response.json()) as { data?: VehicleDetail };
    return body.data ? { state: "ok", vehicle: body.data } : { state: "missing" };
  } catch {
    return { state: "down" };
  }
}

/** The car's latest completed Doctor Check (null when none is published yet). */
export const getReport = (id: number) => read<DoctorReport>(`catalog/showroom/${id}/doctor-check/`, 300);

export type FleetCar = components["schemas"]["FleetCar"];
export type RentalExtra = components["schemas"]["Extra"];
export type Campaign = components["schemas"]["Campaign"];

/**
 * Rental cars a customer can book (optionally at one branch) with their prices, photos and specs. With a
 * stay (branch-local "YYYY-MM-DDTHH:MM"), every car also says whether it is free for all of it; that answer
 * must be current, so a read with dates is never cached.
 */
export async function getFleet(branchId?: number, stay?: { from: string; to: string }): Promise<FleetCar[] | null> {
  const query = new URLSearchParams();
  if (branchId) query.set("branch_id", String(branchId));
  if (stay) {
    query.set("since", `${stay.from}:00`);
    query.set("until", `${stay.to}:00`);
  }
  const path = `rentals/fleet/${query.size ? `?${query}` : ""}`;
  if (!stay) return read<FleetCar[]>(path, 60);
  try {
    const response = await fetch(`${BACKEND_URL}/api/v1/${path}`, { cache: "no-store" });
    if (!response.ok) return null;
    return ((await response.json()) as { data?: FleetCar[] }).data ?? null;
  } catch {
    return null;
  }
}
export const getExtras = () => read<RentalExtra[]>("rentals/extras/", 600);

/** Running promotion campaigns (optionally only those for sales or rentals). */
export const getCampaigns = (usage?: "sale" | "rental") => read<Campaign[]>(`promotions/offers/${usage ? `?usage=${usage}` : ""}`, 120);

/** A published Doctor Check report by its verification code (null = no such code, or backend down). */
export async function verifyReport(code: string): Promise<{ state: "ok"; report: DoctorReport } | { state: "missing" } | { state: "down" }> {
  try {
    const response = await fetch(`${BACKEND_URL}/api/v1/catalog/doctor-check/verify/${encodeURIComponent(code)}/`, { next: { revalidate: 300 } });
    if (response.status === 404) return { state: "missing" };
    if (!response.ok) return { state: "down" };
    const body = (await response.json()) as { data?: DoctorReport };
    return body.data ? { state: "ok", report: body.data } : { state: "missing" };
  } catch {
    return { state: "down" };
  }
}

export type Make = components["schemas"]["Make"];
/** Every make in the catalogue (for the sell / trade-in forms; the showroom facets list only makes on display). */
export const getMakes = () => read<Make[]>("catalog/makes/?page_size=200", 3600);
