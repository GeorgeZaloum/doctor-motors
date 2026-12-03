"use client";

import { useFormatter } from "next-intl";
import { useCallback } from "react";

import { formatMoney } from "@/lib/money";

/** API money fields are decimal strings ("1250.00"); currency comes from the company's billing settings. */
export type Money = string | number;

const toNumber = (value: Money): number => (typeof value === "number" ? value : Number.parseFloat(value));

export function useFormatters() {
  const format = useFormatter();
  // Symbol amounts ("$25,900") wrapped in bidi isolates: see lib/money.ts.
  const money = useCallback((value: Money, currency: string) => formatMoney(value, currency), []);
  const number = useCallback((value: number) => format.number(value, "integer"), [format]);
  /** Short form for KPI tiles ("418K SAR"); pass the full value to screen readers alongside it. */
  const moneyCompact = useCallback((value: Money, currency: string) => formatMoney(toNumber(value), currency, { compact: true }), []);
  const percent = useCallback((value: number) => format.number(value, "percent"), [format]);
  const date = useCallback(
    (value: string | Date) => format.dateTime(typeof value === "string" ? new Date(value) : value, "short"),
    [format],
  );
  const relative = useCallback(
    (value: string | Date) => format.relativeTime(typeof value === "string" ? new Date(value) : value),
    [format],
  );

  /** A decimal amount without a currency (while the company currency is still loading, or in inputs). */
  const amount = useCallback(
    (value: Money) =>
      format.number(toNumber(value), { minimumFractionDigits: 0, maximumFractionDigits: 2, numberingSystem: "latn" }),
    [format],
  );
  /** Money when the currency is known, otherwise the plain amount. */
  const moneyOr = useCallback(
    (value: Money, currency: string | undefined) => (currency ? money(value, currency) : amount(value)),
    [money, amount],
  );

  return { money, moneyOr, moneyCompact, amount, number, percent, date, relative };
}
