/**
 * The driving terms of a rental car (what driving costs beyond the day price) as short sentences, for the fleet
 * cards and the booking page. The numbers come from the backend; this only words them.
 */
import type { components } from "@/lib/api/schema";

export type DrivingTerms = components["schemas"]["DrivingTerms"];

type T = (key: string, values?: Record<string, string | number>) => string;

export interface DrivingLines {
  km: string;
  fuel: string;
  refuel: string | null;
  estimate: string | null;
}

export function drivingLines(terms: DrivingTerms | undefined, t: T, money: (value: string | number) => string, days = 0): DrivingLines | null {
  if (!terms) return null;
  const electric = terms.energy === "electricity";
  const km = terms.unlimited_km
    ? t("unlimited")
    : days
      ? t("kmTrip", { km: (terms.km_per_day * days).toLocaleString("en-US"), fee: money(terms.extra_km_fee) })
      : t("kmDay", { km: terms.km_per_day, fee: money(terms.extra_km_fee) });
  const prepaid = terms.fuel_policy === "prepaid";
  const fuel = prepaid
    ? t(electric ? "prepaidCharge" : "prepaidTank", { price: money(terms.prepaid_price ?? 0) })
    : t(electric ? "fullCharge" : "fullTank");
  const refuel = !prepaid && terms.fee_per_eighth ? t(electric ? "rechargeFee" : "refuelFee", { fee: money(terms.fee_per_eighth) }) : null;
  const estimate = terms.cost_per_100km ? t(electric ? "estimateCharge" : "estimateFuel", { cost: money(terms.cost_per_100km) }) : null;
  return { km, fuel, refuel, estimate };
}
