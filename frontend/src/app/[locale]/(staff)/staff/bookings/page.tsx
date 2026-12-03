import type { Metadata } from "next";

import { LoadError, PageHeader } from "@/components/account/bits";
import { FilterBar, FormDialog } from "@/components/staff/kit";
import { CellLink, DataTable, Muted, Pager, Toolbar } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import { branchChoices, statusChoices } from "@/lib/staff/choices";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { branchNames, customerNames, type SearchParams, staffGet, staffList } from "@/lib/staff/server";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "book.title");

interface Booking {
  id: number;
  vehicle_id: number;
  customer_user_id: number;
  pickup_branch_id: number;
  return_branch_id: number;
  pickup_at: string;
  return_at: string;
  status: string;
  days: number;
  total: string;
  deposit: string;
  invoice_id: number | null;
  deposit_invoice_id: number | null;
  charges_invoice_id: number | null;
  checked_out_at: string | null;
  checked_in_at: string | null;
  cancel_reason: string;
  lines: { label_ar: string; label_en: string; amount: string }[];
  charges: { kind: string; amount: string; description: string }[];
}

interface FleetCar {
  vehicle_id: number;
  title_ar: string;
  title_en: string;
  branch_id: number;
  daily: string;
}

const STATUSES = ["pending_payment", "confirmed", "active", "completed", "cancelled", "expired", "no_show"] as const;
const FUEL = Array.from({ length: 9 }, (_, i) => ({ value: String(i), label: `${i}/8` }));

/** Rental bookings: book for a walk-in customer, hand the car over (check-out), take it back (check-in), cancel. */
export default async function BookingsPage({ searchParams, ...props }: LocaleParams & { searchParams: Promise<SearchParams> }) {
  const { t, f, ar, pill, pager, may } = await staffPage(props, "/staff/bookings", "bookings");
  const search = await searchParams;
  const [list, branches, rentalBranches, fleet] = await Promise.all([
    staffList<Booking>("rentals/bookings/", search, ["status", "day"]),
    branchNames(ar),
    branchChoices(ar, "rentals"),
    staffGet<FleetCar[]>("rentals/fleet/"),
  ]);
  const people = await customerNames(list.rows.map((row) => row.customer_user_id), may("seeCustomers"));
  const carTitle = new Map((fleet ?? []).map((car) => [car.vehicle_id, ar ? car.title_ar : car.title_en]));
  const carOptions = (fleet ?? []).map((car) => ({
    value: String(car.vehicle_id),
    label: `${ar ? car.title_ar : car.title_en} · ${branches.get(car.branch_id) ?? ""} · ${f.money(car.daily)}`,
  }));

  return (
    <div className="grid gap-6">
      <PageHeader
        title={t("book.title")}
        subtitle={t("book.subtitle")}
        action={
          <FormDialog
            trigger={t("book.add")}
            title={t("book.add")}
            description={t("book.addHelp")}
            path="/api/v1/rentals/bookings/"
            variant="accent"
            wide
            fields={[
              { name: "customer_user_id", label: t("book.customerNo"), kind: "number", required: true, help: t("book.customerHelp") },
              { name: "vehicle_id", label: t("kit.car"), kind: "select", required: true, integer: true, options: carOptions, wide: true },
              { name: "pickup_branch_id", label: t("book.pickupBranch"), kind: "select", required: true, integer: true, options: rentalBranches },
              { name: "return_branch_id", label: t("book.returnBranch"), kind: "select", required: true, integer: true, options: rentalBranches },
              { name: "pickup_at", label: t("book.pickup"), kind: "datetime", required: true },
              { name: "return_at", label: t("book.return"), kind: "datetime", required: true },
              { name: "coupon_code", label: t("book.coupon"), kind: "text" },
            ]}
            submit={t("kit.create")}
          />
        }
      />
      <FilterBar
        filters={[
          { name: "status", label: t("kit.status"), kind: "select", options: statusChoices(t, "booking", STATUSES) },
          { name: "day", label: t("book.day"), kind: "date" },
        ]}
      />
      {!list.ok ? (
        <LoadError>{t("kit.loadError")}</LoadError>
      ) : (
        <>
          <DataTable
            caption={t("book.title")}
            rows={list.rows}
            rowKey={(row) => row.id}
            empty={t("book.empty")}
            columns={[
              {
                header: t("kit.car"),
                cell: (row) => (
                  <>
                    <CellLink href={`/staff/cars/${row.vehicle_id}`}>{carTitle.get(row.vehicle_id) ?? (ar ? row.lines[0]?.label_ar : row.lines[0]?.label_en) ?? `#${row.vehicle_id}`}</CellLink>
                    <Muted>{t("book.one", { id: row.id })}</Muted>
                  </>
                ),
              },
              {
                header: t("kit.customer"),
                cell: (row) => <CellLink href={`/staff/customers/${row.customer_user_id}`}>{people.get(row.customer_user_id) ?? `#${row.customer_user_id}`}</CellLink>,
              },
              {
                header: t("book.dates"),
                cell: (row) => (
                  <>
                    <span className="block">{f.dateTime(row.pickup_at)}</span>
                    <Muted>
                      → {f.dateTime(row.return_at)} · {t("book.days", { n: row.days })}
                    </Muted>
                  </>
                ),
                hideSm: true,
              },
              {
                header: t("kit.branch"),
                cell: (row) => (
                  <>
                    {branches.get(row.pickup_branch_id) ?? "—"}
                    {row.return_branch_id !== row.pickup_branch_id ? <Muted>→ {branches.get(row.return_branch_id)}</Muted> : null}
                  </>
                ),
                hideSm: true,
              },
              {
                header: t("kit.total"),
                cell: (row) => (
                  <>
                    {f.money(row.total)}
                    <Muted>
                      {t("book.deposit")} {f.money(row.deposit)}
                    </Muted>
                  </>
                ),
              },
              {
                header: t("kit.status"),
                cell: (row) => (
                  <>
                    {pill("booking", row.status)}
                    {row.cancel_reason ? <Muted>{row.cancel_reason}</Muted> : null}
                    {row.charges.map((charge, index) => (
                      <Muted key={index}>
                        {charge.description || charge.kind}: {f.money(charge.amount)}
                      </Muted>
                    ))}
                  </>
                ),
              },
              {
                header: t("kit.actions"),
                cell: (row) => (
                  <Toolbar>
                    {row.status === "confirmed" ? (
                      <FormDialog
                        trigger={t("book.checkOut")}
                        title={t("book.checkOut")}
                        description={t("book.checkOutHelp")}
                        path={`/api/v1/rentals/bookings/${row.id}/check-out/`}
                        fields={[
                          { name: "odometer_km", label: t("book.odometer"), kind: "number", required: true },
                          { name: "fuel_eighths", label: t("book.fuel"), kind: "select", required: true, integer: true, options: FUEL, value: "8" },
                          { name: "damage_notes", label: t("book.damage"), kind: "textarea" },
                        ]}
                        submit={t("book.checkOut")}
                        variant="accent"
                      />
                    ) : null}
                    {row.status === "active" ? (
                      <FormDialog
                        trigger={t("book.checkIn")}
                        title={t("book.checkIn")}
                        description={t("book.checkInHelp")}
                        path={`/api/v1/rentals/bookings/${row.id}/check-in/`}
                        fields={[
                          { name: "odometer_km", label: t("book.odometer"), kind: "number", required: true },
                          { name: "fuel_eighths", label: t("book.fuel"), kind: "select", required: true, integer: true, options: FUEL, value: "8" },
                          { name: "damage_notes", label: t("book.damage"), kind: "textarea" },
                          { name: "damage_amount", label: t("book.damageAmount"), kind: "money" },
                        ]}
                        submit={t("book.checkIn")}
                        variant="accent"
                      />
                    ) : null}
                    {["pending_payment", "confirmed"].includes(row.status) ? (
                      <FormDialog
                        trigger={t("book.cancel")}
                        title={t("book.cancel")}
                        path={`/api/v1/rentals/bookings/${row.id}/cancel/`}
                        fields={[{ name: "reason", label: t("kit.reason"), kind: "text", required: true }]}
                        submit={t("book.cancel")}
                        variant="ghost"
                      />
                    ) : null}
                    {row.invoice_id && may("seeBilling") ? <CellLink href={`/staff/invoices/${row.invoice_id}`}>{t("book.invoice")}</CellLink> : null}
                  </Toolbar>
                ),
              },
            ]}
          />
          <Pager pagination={list.pagination} search={search} base="/staff/bookings" labels={pager} />
        </>
      )}
    </div>
  );
}
