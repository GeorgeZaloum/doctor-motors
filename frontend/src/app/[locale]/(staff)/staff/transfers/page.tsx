import type { Metadata } from "next";

import { LoadError, PageHeader } from "@/components/account/bits";
import { ActionButton, FilterBar } from "@/components/staff/kit";
import { CellLink, DataTable, Muted, Pager, Toolbar } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import { branchChoices, statusChoices } from "@/lib/staff/choices";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { branchNames, carNames, type SearchParams, staffList } from "@/lib/staff/server";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "transfer.title");

interface Transfer {
  id: number;
  vehicle_id: number;
  stock_number: string;
  from_branch_id: number;
  to_branch_id: number;
  status: string;
  note: string;
  created_at: string;
  updated_at: string;
}

/** Cars on the road between branches: mark arrived or cancel. New transfers start from a car's page. */
export default async function TransfersPage({ searchParams, ...props }: LocaleParams & { searchParams: Promise<SearchParams> }) {
  const { t, f, ar, pill, pager, session } = await staffPage(props, "/staff/transfers", "transfers");
  const search = await searchParams;
  const [list, branches, branchOptions] = await Promise.all([
    staffList<Transfer>("catalog/transfers/", search, ["status", "branch_id"]),
    branchNames(ar),
    branchChoices(ar),
  ]);
  const cars = await carNames(list.rows.map((row) => row.vehicle_id), ar);
  return (
    <div className="grid gap-6">
      <PageHeader title={t("transfer.title")} subtitle={t("transfer.subtitle")} />
      <FilterBar
        filters={[
          { name: "status", label: t("kit.status"), kind: "select", options: statusChoices(t, "transfer", ["in_transit", "completed", "cancelled"]) },
          ...(session.branchId ? [] : [{ name: "branch_id", label: t("kit.branch"), kind: "select" as const, options: branchOptions }]),
        ]}
      />
      {!list.ok ? (
        <LoadError>{t("kit.loadError")}</LoadError>
      ) : (
        <>
          <DataTable
            caption={t("transfer.title")}
            rows={list.rows}
            rowKey={(row) => row.id}
            empty={t("transfer.empty")}
            columns={[
              {
                header: t("kit.car"),
                cell: (row) => (
                  <>
                    <CellLink href={`/staff/cars/${row.vehicle_id}`}>{cars.get(row.vehicle_id)?.title ?? `#${row.vehicle_id}`}</CellLink>
                    <Muted>
                      <span dir="ltr">{row.stock_number}</span>
                    </Muted>
                  </>
                ),
              },
              { header: t("kit.from"), cell: (row) => branches.get(row.from_branch_id) ?? "—" },
              { header: t("kit.to"), cell: (row) => branches.get(row.to_branch_id) ?? "—" },
              { header: t("kit.date"), cell: (row) => f.dateTime(row.created_at), hideSm: true },
              { header: t("kit.notes"), cell: (row) => row.note || "—", hideSm: true },
              { header: t("kit.status"), cell: (row) => pill("transfer", row.status) },
              {
                header: t("kit.actions"),
                cell: (row) =>
                  row.status === "in_transit" ? (
                    <Toolbar>
                      <ActionButton path={`/api/v1/catalog/transfers/${row.id}/complete/`} label={t("transfer.arrived")} variant="accent" />
                      <ActionButton path={`/api/v1/catalog/transfers/${row.id}/cancel/`} label={t("transfer.cancel")} confirm={t("kit.areYouSure")} variant="ghost" />
                    </Toolbar>
                  ) : null,
              },
            ]}
          />
          <Pager pagination={list.pagination} search={search} base="/staff/transfers" labels={pager} />
        </>
      )}
    </div>
  );
}
