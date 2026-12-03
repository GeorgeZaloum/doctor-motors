/**
 * The few lines every staff page starts with: locale, guard for its section, translations, formatters, abilities.
 */
import { getTranslations } from "next-intl/server";

import { StatusPill, type Tone } from "@/components/account/bits";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { serverFormat } from "@/lib/account/format";
import {
  BOOKING_TONE,
  DEAL_TONE,
  DRIVE_TONE,
  INVOICE_TONE,
  RESERVATION_TONE,
  SELL_TONE,
} from "@/lib/account/status";

import { can, CAN, type SectionKey } from "./nav";
import { requireStaff } from "./server";

const TONES: Record<string, Record<string, Tone>> = {
  invoice: INVOICE_TONE,
  reservation: RESERVATION_TONE,
  drive: DRIVE_TONE,
  deal: DEAL_TONE,
  booking: BOOKING_TONE,
  sell: SELL_TONE,
  vehicle: { draft: "neutral", available: "success", reserved: "warning", sold: "info", rented: "info", maintenance: "warning", in_transit: "info", retired: "neutral" },
  lead: { new: "warning", contacted: "info", test_drive: "info", negotiating: "warning", won: "success", lost: "neutral" },
  transfer: { pending: "warning", in_transit: "info", completed: "success", cancelled: "neutral" },
  payment: { pending: "warning", succeeded: "success", failed: "danger", refunded: "neutral", partially_refunded: "warning", cancelled: "neutral" },
  payable: { open: "warning", paid: "success", cancelled: "neutral" },
  inspection: { draft: "warning", completed: "success" },
  account: { active: "success", suspended: "danger", invited: "warning" },
};

/** Staff pages build many keys at run time (statuses, enums), so the translator is typed loosely here. */
export type LooseT = ((key: string, values?: Record<string, string | number | Date>) => string) & { has: (key: string) => boolean };

export async function staffPage(props: LocaleParams, here: string, section: SectionKey) {
  const locale = await resolveLocale(props);
  const session = await requireStaff(locale, here, section);
  const t = (await getTranslations({ locale, namespace: "Staff" })) as unknown as LooseT;
  const f = await serverFormat(locale);
  const pill = (kind: string, value: string | null | undefined) => {
    const v = value ?? "";
    const key = `status.${kind}.${v}`;
    return <StatusPill tone={TONES[kind]?.[v] ?? "neutral"}>{t.has(key) ? t(key) : v || "—"}</StatusPill>;
  };
  return {
    locale,
    ar: locale === "ar",
    session,
    t,
    f,
    pill,
    may: (ability: keyof typeof CAN) => can(session.role, ability),
    pager: { previous: t("kit.previous"), next: t("kit.next"), page: t("kit.pages") },
    /** An enum value's label from Staff.enums.<group>, falling back to the raw value. */
    word: (group: string, value: string | null | undefined) => {
      if (!value) return "—";
      const key = `enums.${group}.${value}`;
      return t.has(key) ? t(key) : value;
    },
  };
}

export type StaffPage = Awaited<ReturnType<typeof staffPage>>;

export async function staffTitle(props: LocaleParams, key: string) {
  const t = (await getTranslations({ locale: await resolveLocale(props), namespace: "Staff" })) as unknown as LooseT;
  return { title: t(key), robots: { index: false } };
}

/** The time this request is rendered at (server pages compare dates against it; one value per render). */
export const requestTime = (): number => Date.now();
