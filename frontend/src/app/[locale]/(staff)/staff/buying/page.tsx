import type { Metadata } from "next";

import { LoadError, PageHeader } from "@/components/account/bits";
import { FilterBar, FormDialog } from "@/components/staff/kit";
import { CellLink, DataTable, Muted, Pager, Panel } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import { enumChoices, statusChoices } from "@/lib/staff/choices";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { branchNames, customerNames, type SearchParams, staffList } from "@/lib/staff/server";
import { makeModelChoices } from "@/lib/staff/vocab";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "buy.title");

export interface SellRequest {
  id: number;
  purpose: string;
  status: string;
  branch_id: number;
  make_id: number;
  model_id: number;
  trim: string;
  year: number;
  mileage_km: number;
  fuel_type: string;
  transmission: string;
  exterior_color: string;
  self_condition: string;
  accident_history: string;
  asking_price: string | null;
  notes: string;
  estimate_low: string | null;
  estimate_high: string | null;
  appointment_at: string | null;
  vehicle_id: number | null;
  purchased_at: string | null;
  created_at: string;
  photos: string[];
  offers: { id: number; amount: string; expires_at: string; status: string; responded_at: string | null; created_at: string }[];
  customer_user_id: number;
  assigned_user_id: number | null;
  appraisal: { mileage_km: number; findings: string; appraised_value: string; appraiser_user_id: number; created_at: string } | null;
}

interface ValuationBase {
  id: number;
  model_id: number;
  year: number;
  retail_value: string;
  updated_at: string;
}

const STATUSES = ["submitted", "appointment", "appraised", "offered", "accepted", "rejected", "expired", "purchased", "credited", "cancelled"] as const;

/** Cars people want to sell us (or trade in): appointment, appraisal, binding offer, purchase. Plus the price book. */
export default async function BuyingPage({ searchParams, ...props }: LocaleParams & { searchParams: Promise<SearchParams> }) {
  const { t, f, ar, pill, pager, may, word } = await staffPage(props, "/staff/buying", "buying");
  const search = await searchParams;
  const [list, branches, names, bases] = await Promise.all([
    staffList<SellRequest>("acquisitions/requests/", search, ["purpose", "status"]),
    branchNames(ar),
    makeModelChoices(ar),
    staffList<ValuationBase>("acquisitions/valuation-bases/", {}, [], 50),
  ]);
  const people = await customerNames(list.rows.map((row) => row.customer_user_id), may("seeCustomers"));
  const carTitle = (row: { make_id?: number; model_id: number; year: number }) =>
    `${row.make_id ? (names.makeName.get(row.make_id) ?? "") : ""} ${names.modelName.get(row.model_id) ?? `#${row.model_id}`} ${row.year}`.trim();

  return (
    <div className="grid gap-6">
      <PageHeader title={t("buy.title")} subtitle={t("buy.subtitle")} />
      <FilterBar
        filters={[
          { name: "purpose", label: t("buy.purpose"), kind: "select", options: enumChoices(t, "purpose", ["sell", "trade_in"]) },
          { name: "status", label: t("kit.status"), kind: "select", options: statusChoices(t, "sell", STATUSES) },
        ]}
      />
      {!list.ok ? (
        <LoadError>{t("kit.loadError")}</LoadError>
      ) : (
        <>
          <DataTable
            caption={t("buy.title")}
            rows={list.rows}
            rowKey={(row) => row.id}
            empty={t("buy.empty")}
            columns={[
              {
                header: t("kit.car"),
                cell: (row) => (
                  <>
                    <CellLink href={`/staff/buying/${row.id}`}>{carTitle(row)}</CellLink>
                    <Muted>
                      {f.number(row.mileage_km)} {t("buy.km")} · {word("selfCondition", row.self_condition)}
                    </Muted>
                  </>
                ),
              },
              {
                header: t("kit.customer"),
                cell: (row) => <CellLink href={`/staff/customers/${row.customer_user_id}`}>{people.get(row.customer_user_id) ?? `#${row.customer_user_id}`}</CellLink>,
              },
              { header: t("buy.purpose"), cell: (row) => word("purpose", row.purpose), hideSm: true },
              {
                header: t("buy.estimate"),
                cell: (row) => (row.estimate_low && row.estimate_high ? `${f.money(row.estimate_low)} – ${f.money(row.estimate_high)}` : "—"),
                hideSm: true,
              },
              { header: t("buy.asking"), cell: (row) => (row.asking_price ? f.money(row.asking_price) : "—"), hideSm: true },
              { header: t("kit.branch"), cell: (row) => branches.get(row.branch_id) ?? "—", hideSm: true },
              { header: t("kit.created"), cell: (row) => f.date(row.created_at), hideSm: true },
              { header: t("kit.status"), cell: (row) => pill("sell", row.status) },
            ]}
          />
          <Pager pagination={list.pagination} search={search} base="/staff/buying" labels={pager} />
        </>
      )}

      <Panel
        title={t("buy.bases")}
        action={
          may("salesManager") ? (
            <FormDialog
              trigger={t("buy.addBase")}
              title={t("buy.addBase")}
              description={t("buy.basesHelp")}
              path="/api/v1/acquisitions/valuation-bases/"
              fields={[
                { name: "make_id", label: t("buy.make"), kind: "select", required: true, integer: true, options: names.makes },
                { name: "model_id", label: t("buy.model"), kind: "select", required: true, integer: true, options: names.models, dependsOn: "make_id" },
                { name: "year", label: t("buy.year"), kind: "number", required: true, min: 1980, max: 2030 },
                { name: "retail_value", label: t("buy.retail"), kind: "money", required: true },
              ]}
              submit={t("kit.save")}
            />
          ) : null
        }
      >
        <p className="text-sm text-muted-foreground">{t("buy.basesHelp")}</p>
        <DataTable
          caption={t("buy.bases")}
          rows={bases.rows}
          rowKey={(row) => row.id}
          empty={t("buy.basesEmpty")}
          columns={[
            { header: t("kit.car"), cell: (row) => carTitle(row) },
            { header: t("buy.retail"), cell: (row) => f.money(row.retail_value) },
            { header: t("buy.updated"), cell: (row) => f.date(row.updated_at) },
          ]}
        />
      </Panel>
    </div>
  );
}
