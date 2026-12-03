import type { Tone } from "@/components/account/bits";

/** Colour of each backend status, per kind of record. Labels live in messages (Account.*.statuses). */
export const INVOICE_TONE: Record<string, Tone> = {
  issued: "warning",
  partially_paid: "warning",
  overdue: "danger",
  paid: "success",
  void: "neutral",
  refunded: "neutral",
};

export const RESERVATION_TONE: Record<string, Tone> = {
  pending_payment: "warning",
  active: "success",
  converted: "info",
  expired: "neutral",
  cancelled: "neutral",
};

export const DRIVE_TONE: Record<string, Tone> = {
  requested: "warning",
  confirmed: "success",
  completed: "info",
  no_show: "danger",
  cancelled: "neutral",
};

export const DEAL_TONE: Record<string, Tone> = {
  draft: "neutral",
  pending_approval: "warning",
  awaiting_signature: "warning",
  awaiting_payment: "warning",
  paid: "success",
  delivered: "info",
  cancelled: "neutral",
};

export const BOOKING_TONE: Record<string, Tone> = {
  pending_payment: "warning",
  confirmed: "success",
  active: "info",
  completed: "neutral",
  cancelled: "neutral",
  expired: "neutral",
  no_show: "danger",
};

export const SELL_TONE: Record<string, Tone> = {
  submitted: "warning",
  appointment: "info",
  appraised: "info",
  offered: "warning",
  accepted: "success",
  rejected: "neutral",
  expired: "neutral",
  purchased: "success",
  credited: "success",
  cancelled: "neutral",
};

export const isPayable = (invoice: { status?: string | null; balance: string }) =>
  ["issued", "partially_paid", "overdue"].includes(invoice.status ?? "") && Number(invoice.balance) > 0;
