import type { Metadata } from "next";

import { LoadError, PageHeader } from "@/components/account/bits";
import { FilterBar, FormDialog } from "@/components/staff/kit";
import { CellLink, DataTable, Pager } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import { statusChoices } from "@/lib/staff/choices";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { branchNames, carNames, customerNames, type SearchParams, staffGet, staffList } from "@/lib/staff/server";
import type { VehicleRecord } from "@/lib/staff/vehicle-form";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "deal.title");

export interface Deal {
  id: number;
  customer_user_id: number;
  vehicle_id: number;
  branch_id: number;
  agent_user_id: number | null;
  status: string;
  payment_type: string;
  list_price: string;
  agreed_price: string | null;
  final_amount: string | null;
  created_at: string;
}

const STATUSES = ["draft", "pending_approval", "awaiting_signature", "awaiting_payment", "paid", "delivered", "cancelled"] as const;

/** Sales deals from draft to delivery. A deal starts from an active reservation or here for a walk-in customer. */
export default async function DealsPage({ searchParams, ...props }: LocaleParams & { searchParams: Promise<SearchParams> }) {
  const { t, f, ar, pill, pager, word } = await staffPage(props, "/staff/deals", "deals");
  const search = await searchParams;
  const [list, branches, customers, stock] = await Promise.all([
    staffList<Deal>("sales/deals/", search, ["status"]),
    branchNames(ar),
    staffGet<{ id: number; full_name: string; email: string }[]>("customers/?page_size=100"),
    staffGet<VehicleRecord[]>("catalog/vehicles/?status=available&usage=sale&page_size=100"),
  ]);
  const [cars, people] = await Promise.all([
    carNames(list.rows.map((row) => row.vehicle_id), ar),
    customerNames(list.rows.map((row) => row.customer_user_id), true),
  ]);
  return (
    <div className="grid gap-6">
      <PageHeader
        title={t("deal.title")}
        subtitle={t("deal.subtitle")}
        action={
          <FormDialog
            trigger={t("deal.new")}
            title={t("deal.new")}
            description={t("deal.newHelp")}
            path="/api/v1/sales/deals/"
            variant="accent"
            go="/staff/deals/{id}"
            fields={[
              {
                name: "customer_user_id",
                label: t("kit.customer"),
                kind: "select",
                required: true,
                integer: true,
                wide: true,
                options: (customers ?? []).map((c) => ({ value: String(c.id), label: `${c.full_name || c.email} · ${c.email}` })),
                help: t("deal.customerHelp"),
              },
              {
                name: "vehicle_id",
                label: t("kit.car"),
                kind: "select",
                required: true,
                integer: true,
                wide: true,
                options: (stock ?? []).map((v) => ({
                  value: String(v.id),
                  label: `${ar ? v.make.name_ar : v.make.name_en} ${ar ? v.model.name_ar : v.model.name_en} ${v.year} · ${v.stock_number}${v.list_price ? ` · ${f.money(v.list_price)}` : ""}`,
                })),
              },
            ]}
            submit={t("kit.create")}
          />
        }
      />
      <FilterBar filters={[{ name: "status", label: t("kit.status"), kind: "select", options: statusChoices(t, "deal", STATUSES) }]} />
      {!list.ok ? (
        <LoadError>{t("kit.loadError")}</LoadError>
      ) : (
        <>
          <DataTable
            caption={t("deal.title")}
            rows={list.rows}
            rowKey={(row) => row.id}
            empty={t("deal.empty")}
            columns={[
              { header: t("kit.id"), cell: (row) => <CellLink href={`/staff/deals/${row.id}`}>#{row.id}</CellLink> },
              { header: t("kit.car"), cell: (row) => cars.get(row.vehicle_id)?.title ?? `#${row.vehicle_id}` },
              { header: t("kit.customer"), cell: (row) => people.get(row.customer_user_id) ?? `#${row.customer_user_id}` },
              { header: t("deal.payment"), cell: (row) => word("paymentType", row.payment_type), hideSm: true },
              { header: t("deal.final"), cell: (row) => f.money(row.final_amount ?? row.agreed_price ?? row.list_price) },
              { header: t("kit.branch"), cell: (row) => branches.get(row.branch_id) ?? "—", hideSm: true },
              { header: t("kit.created"), cell: (row) => f.date(row.created_at), hideSm: true },
              { header: t("kit.status"), cell: (row) => pill("deal", row.status) },
            ]}
          />
          <Pager pagination={list.pagination} search={search} base="/staff/deals" labels={pager} />
        </>
      )}
    </div>
  );
}
