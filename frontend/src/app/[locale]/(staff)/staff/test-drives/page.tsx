import type { Metadata } from "next";

import { LoadError, PageHeader } from "@/components/account/bits";
import { FilterBar, FormDialog } from "@/components/staff/kit";
import { CellLink, DataTable, Muted, Pager } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import { statusChoices } from "@/lib/staff/choices";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { branchNames, carNames, customerNames, type SearchParams, staffList } from "@/lib/staff/server";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "drive.title");

interface Drive {
  id: number;
  vehicle_id: number;
  branch_id: number;
  customer_user_id: number;
  starts_at: string;
  ends_at: string;
  status: string;
  agent_user_id: number | null;
  feedback: string;
}

const STATUSES = ["requested", "confirmed", "completed", "no_show", "cancelled"] as const;
const NEXT: Record<string, string[]> = { requested: ["confirmed", "cancelled"], confirmed: ["completed", "no_show", "cancelled"] };

/** Test drives booked by customers: confirm, then record how it went. */
export default async function DrivesPage({ searchParams, ...props }: LocaleParams & { searchParams: Promise<SearchParams> }) {
  const { t, f, ar, pill, pager, may } = await staffPage(props, "/staff/test-drives", "drives");
  const search = await searchParams;
  const [list, branches] = await Promise.all([staffList<Drive>("sales/test-drives/", search, ["status", "mine"]), branchNames(ar)]);
  const [cars, people] = await Promise.all([
    carNames(list.rows.map((row) => row.vehicle_id), ar),
    customerNames(list.rows.map((row) => row.customer_user_id), may("seeCustomers")),
  ]);
  return (
    <div className="grid gap-6">
      <PageHeader title={t("drive.title")} subtitle={t("drive.subtitle")} />
      <FilterBar
        filters={[
          { name: "status", label: t("kit.status"), kind: "select", options: statusChoices(t, "drive", STATUSES) },
          { name: "mine", label: t("kit.mine"), kind: "select", options: [{ value: "true", label: t("kit.yes") }] },
        ]}
      />
      {!list.ok ? (
        <LoadError>{t("kit.loadError")}</LoadError>
      ) : (
        <>
          <DataTable
            caption={t("drive.title")}
            rows={list.rows}
            rowKey={(row) => row.id}
            empty={t("drive.empty")}
            columns={[
              { header: t("kit.when"), cell: (row) => <span className="font-medium">{f.dateTime(row.starts_at)}</span> },
              { header: t("kit.car"), cell: (row) => <CellLink href={`/staff/cars/${row.vehicle_id}`}>{cars.get(row.vehicle_id)?.title ?? `#${row.vehicle_id}`}</CellLink> },
              {
                header: t("kit.customer"),
                cell: (row) => <CellLink href={`/staff/customers/${row.customer_user_id}`}>{people.get(row.customer_user_id) ?? `#${row.customer_user_id}`}</CellLink>,
              },
              { header: t("kit.branch"), cell: (row) => branches.get(row.branch_id) ?? "—", hideSm: true },
              {
                header: t("kit.status"),
                cell: (row) => (
                  <>
                    {pill("drive", row.status)}
                    {row.feedback ? <Muted>{row.feedback}</Muted> : null}
                  </>
                ),
              },
              {
                header: t("kit.actions"),
                cell: (row) =>
                  NEXT[row.status] ? (
                    <FormDialog
                      trigger={t("drive.update")}
                      title={t("drive.update")}
                      path={`/api/v1/sales/test-drives/${row.id}/move/`}
                      fields={[
                        { name: "to_status", label: t("kit.status"), kind: "select", required: true, options: statusChoices(t, "drive", NEXT[row.status]) },
                        { name: "feedback", label: t("drive.feedback"), kind: "textarea", value: row.feedback },
                      ]}
                      submit={t("kit.save")}
                      variant="ghost"
                    />
                  ) : null,
              },
            ]}
          />
          <Pager pagination={list.pagination} search={search} base="/staff/test-drives" labels={pager} />
        </>
      )}
    </div>
  );
}
