import { getFormatter } from "next-intl/server";

import { CURRENCY } from "@/lib/business";
import { formatMoney } from "@/lib/money";

/** Money / date formatting for server components, matching the client `useFormatters` (Latin digits). */
export async function serverFormat(locale: "ar" | "en") {
  const format = await getFormatter({ locale });
  return {
    money: (value: string | number | null | undefined, currency: string = CURRENCY) => formatMoney(value, currency),
    number: (value: number) => format.number(value, { numberingSystem: "latn" }),
    date: (value: string | Date) =>
      format.dateTime(new Date(value), { dateStyle: "medium", numberingSystem: "latn" }),
    /** A naive branch-local stamp ("2026-12-01T10:00") shown exactly as written. */
    wall: (stamp: string) =>
      format.dateTime(new Date(`${stamp.slice(0, 16)}:00Z`), {
        dateStyle: "medium",
        timeStyle: "short",
        timeZone: "UTC",
        numberingSystem: "latn",
      }),
    dateTime: (value: string | Date) =>
      format.dateTime(new Date(value), { dateStyle: "medium", timeStyle: "short", numberingSystem: "latn" }),
  };
}

export type ServerFormat = Awaited<ReturnType<typeof serverFormat>>;
