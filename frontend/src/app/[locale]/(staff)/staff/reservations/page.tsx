import type { Metadata } from "next";

import { LoadError, PageHeader } from "@/components/account/bits";
import { ActionButton, FilterBar } from "@/components/staff/kit";
import { CellLink, DataTable, Muted, Pager } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import { statusChoices } from "@/lib/staff/choices";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { branchNames, carNames, customerNames, type SearchParams, staffList } from "@/lib/staff/server";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "resv.title");

interface Reservation {
  id: number;
  vehicle_id: number;
  branch_id: number;
  customer_user_id: number;
  deposit: string;
  invoice_id: number | null;
  status: string;
  expires_at: string | null;
  paid_at: string | null;
  closed_reason: string;
  created_at: string;
}

/** Cars held by a paid deposit. An active reservation becomes a deal (the deposit is credited to the price). */
export default async function ReservationsPage({ searchParams, ...props }: LocaleParams & { searchParams: Promise<SearchParams> }) {
  const { t, f, ar, pill, pager, may } = await staffPage(props, "/staff/reservations", "reservations");
  const search = await searchParams;
  const [list, branches] = await Promise.all([staffList<Reservation>("sales/reservations/", search, ["status"]), branchNames(ar)]);
  const [cars, people] = await Promise.all([
    carNames(list.rows.map((row) => row.vehicle_id), ar),
    customerNames(list.rows.map((row) => row.customer_user_id), may("seeCustomers")),
  ]);
  return (
    <div className="grid gap-6">
      <PageHeader title={t("resv.title")} subtitle={t("resv.subtitle")} />
      <FilterBar
        filters={[{ name: "status", label: t("kit.status"), kind: "select", options: statusChoices(t, "reservation", ["pending_payment", "active", "converted", "expired", "cancelled"]) }]}
      />
      {!list.ok ? (
        <LoadError>{t("kit.loadError")}</LoadError>
      ) : (
        <>
          <DataTable
            caption={t("resv.title")}
            rows={list.rows}
            rowKey={(row) => row.id}
            empty={t("resv.empty")}
            columns={[
              { header: t("kit.car"), cell: (row) => <CellLink href={`/staff/cars/${row.vehicle_id}`}>{cars.get(row.vehicle_id)?.title ?? `#${row.vehicle_id}`}</CellLink> },
              {
                header: t("kit.customer"),
                cell: (row) => <CellLink href={`/staff/customers/${row.customer_user_id}`}>{people.get(row.customer_user_id) ?? `#${row.customer_user_id}`}</CellLink>,
              },
              { header: t("resv.deposit"), cell: (row) => f.money(row.deposit) },
              { header: t("kit.branch"), cell: (row) => branches.get(row.branch_id) ?? "—", hideSm: true },
              { header: t("resv.expires"), cell: (row) => (row.expires_at ? f.dateTime(row.expires_at) : "—"), hideSm: true },
              {
                header: t("kit.status"),
                cell: (row) => (
                  <>
                    {pill("reservation", row.status)}
                    {row.closed_reason ? <Muted>{row.closed_reason}</Muted> : null}
                  </>
                ),
              },
              {
                header: t("kit.actions"),
                cell: (row) =>
                  row.status === "active" ? (
                    <ActionButton
                      path="/api/v1/sales/deals/"
                      body={{ customer_user_id: row.customer_user_id, vehicle_id: row.vehicle_id, reservation_id: row.id }}
                      label={t("resv.toDeal")}
                      variant="accent"
                      go="/staff/deals/{id}"
                    />
                  ) : null,
              },
            ]}
          />
          <Pager pagination={list.pagination} search={search} base="/staff/reservations" labels={pager} />
        </>
      )}
    </div>
  );
}
