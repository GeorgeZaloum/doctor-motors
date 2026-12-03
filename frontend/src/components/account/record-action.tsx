"use client";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/browser";
import { unwrap } from "@/lib/api/envelope";

import { useAction } from "./use-action";

/**
 * One-click changes on a customer's own record, chosen by name (server pages cannot pass functions).
 * Each one asks for confirmation first when `confirm` is set, then refreshes the page.
 */
const ACTIONS = {
  cancelReservation: async (id: number) =>
    unwrap(await api.POST("/api/v1/sales/me/reservations/{reservation_id}/cancel/", { params: { path: { reservation_id: id } } })),
  cancelDrive: async (id: number) =>
    unwrap(await api.POST("/api/v1/sales/me/test-drives/{drive_id}/cancel/", { params: { path: { drive_id: id } } })),
  cancelBooking: async (id: number) =>
    unwrap(await api.POST("/api/v1/rentals/me/bookings/{booking_id}/cancel/", { params: { path: { booking_id: id } } })),
  cancelSellRequest: async (id: number) =>
    unwrap(await api.POST("/api/v1/acquisitions/me/requests/{request_id}/cancel/", { params: { path: { request_id: id } } })),
  acceptOffer: async (id: number) =>
    unwrap(await api.POST("/api/v1/acquisitions/me/requests/{request_id}/offer/answer/", { params: { path: { request_id: id } }, body: { accept: true } })),
  rejectOffer: async (id: number) =>
    unwrap(await api.POST("/api/v1/acquisitions/me/requests/{request_id}/offer/answer/", { params: { path: { request_id: id } }, body: { accept: false } })),
  removeWish: async (id: number) =>
    unwrap(await api.DELETE("/api/v1/sales/me/wishlist/{vehicle_id}/", { params: { path: { vehicle_id: id } } })),
} as const;

export type RecordActionName = keyof typeof ACTIONS;

export function RecordAction({
  action,
  id,
  label,
  confirm,
  variant = "outline",
}: {
  action: RecordActionName;
  id: number;
  label: string;
  confirm?: string;
  variant?: "outline" | "ghost" | "accent" | "destructive";
}) {
  const t = useTranslations("Errors");
  const { run, busy, error } = useAction();
  return (
    <span className="inline-grid gap-1">
      <Button
        size="sm"
        variant={variant}
        loading={busy}
                onClick={() => {
          if (confirm && !window.confirm(confirm)) return;
          void run(() => (ACTIONS[action] as (target: number) => Promise<unknown>)(id));
        }}
      >
        {label}
      </Button>
      {error ? (
        <span role="alert" className="text-xs text-destructive">
          {error || t("generic")}
        </span>
      ) : null}
    </span>
  );
}
