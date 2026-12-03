/** Select options shared by several staff pages (loaded on the server, cached per request). */
import { cache } from "react";

import type { Choice } from "./form";
import { branchList, staffGet } from "./server";

export const branchChoices = cache(async (ar: boolean, only?: "sales" | "rentals"): Promise<Choice[]> =>
  (await branchList())
    .filter((b) => !only || (only === "sales" ? b.offers_sales !== false : b.offers_rentals !== false))
    .map((b) => ({ value: String(b.id), label: ar ? b.name_ar : b.name_en })),
);

interface Feature {
  code: string;
  name_ar: string;
  name_en: string;
  category: string;
}

export const featureList = cache(async (): Promise<Feature[]> => (await staffGet<Feature[]>("catalog/features/")) ?? []);

export async function featureChoices(ar: boolean): Promise<Choice[]> {
  return (await featureList()).map((f) => ({ value: f.code, label: ar ? f.name_ar : f.name_en }));
}

/** Translated choices for a Staff.enums group. */
export function enumChoices(t: (key: string) => string, group: string, values: readonly string[]): Choice[] {
  return values.map((value) => ({ value, label: t(`enums.${group}.${value}`) }));
}

/** Translated choices for a Staff.status group. */
export function statusChoices(t: (key: string) => string, group: string, values: readonly string[]): Choice[] {
  return values.map((value) => ({ value, label: t(`status.${group}.${value}`) }));
}

export const VEHICLE_STATUSES = ["draft", "available", "reserved", "sold", "rented", "maintenance", "in_transit", "retired"] as const;
export const PAY_METHODS = ["cash", "bank_transfer", "pos_card", "cheque"] as const;
