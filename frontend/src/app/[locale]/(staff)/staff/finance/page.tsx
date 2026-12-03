import type { Metadata } from "next";

import { PageHeader } from "@/components/account/bits";
import { FilterBar, FormDialog } from "@/components/staff/kit";
import { CellLink, DataTable, Muted, Panel } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import { enumChoices, PAY_METHODS } from "@/lib/staff/choices";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { branchNames, customerNames, type SearchParams, staffGet, staffList } from "@/lib/staff/server";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "fin.title");

interface Payable {
  id: number;
  kind: string;
  payee_user_id: number | null;
  branch_id: number;
  amount: string;
  status: string;
  method: string;
  reference: string;
  paid_at: string | null;
  description: string;
  created_at: string;
}

interface Plan {
  id: number;
  customer_user_id: number;
  branch_id: number;
  price: string;
  down_payment: string;
  financed: string;
  months: number;
  annual_rate_percent: string;
  monthly_amount: string;
  status: string;
  installments: { number: number; due_date: string; amount: string; invoice: { status: string } | number | null }[];
}

interface TrialRow {
  code: string;
  name_ar: string;
  name_en: string;
  type: string;
  debit: string;
  credit: string;
  balance: string;
}

interface CashRow {
  branch_id: number | null;
  method: string;
  received: string;
  refunded: string | null;
  net: string;
}

const isoDay = (value: unknown) => (typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value) ? value : null);

/** The accountant's desk: money we owe (cars bought, commissions), installment plans, the day's cash, the trial balance. */
export default async function FinancePage({ searchParams, ...props }: LocaleParams & { searchParams: Promise<SearchParams> }) {
  const { t, f, ar, pill, word } = await staffPage(props, "/staff/finance", "finance");
  const search = await searchParams;
  const day = isoDay(search.day) ?? new Date().toISOString().slice(0, 10);
  const until = isoDay(search.until);
  const [payables, plans, cash, trial, branches] = await Promise.all([
    staffList<Payable>("billing/payables/", search, ["kind", "status"], 50),
    staffList<Plan>("billing/installment-plans/", {}, [], 50),
    staffGet<CashRow[]>(`billing/reports/daily-cash/?day=${day}`),
    staffGet<TrialRow[]>(`billing/ledger/trial-balance/${until ? `?until=${until}` : ""}`),
    branchNames(ar),
  ]);
  const people = await customerNames(
    [...payables.rows.map((row) => row.payee_user_id), ...plans.rows.map((row) => row.customer_user_id)],
    true,
  );
  const trialRows = [...(trial ?? [])].sort((a, b) => a.code.localeCompare(b.code));
  const sum = (rows: TrialRow[], key: "debit" | "credit") => rows.reduce((total, row) => total + Number(row[key]), 0);
  const cashTotal = (cash ?? []).reduce((total, row) => total + Number(row.net), 0);

  return (
    <div className="grid gap-6">
      <PageHeader title={t("fin.title")} subtitle={t("fin.subtitle")} />

      <Panel title={t("fin.payables")}>
        <FilterBar
          filters={[
            { name: "status", label: t("kit.status"), kind: "select", options: [{ value: "open", label: t("status.payable.open") }, { value: "paid", label: t("status.payable.paid") }] },
            { name: "kind", label: t("kit.kind"), kind: "select", options: enumChoices(t, "payableKind", ["vehicle_purchase", "commission"]) },
          ]}
        />
        <DataTable
          caption={t("fin.payables")}
          rows={payables.rows}
          rowKey={(row) => row.id}
          empty={t("fin.noPayables")}
          columns={[
            {
              header: t("kit.kind"),
              cell: (row) => (
                <>
                  {word("payableKind", row.kind)}
                  {row.description ? <Muted>{row.description}</Muted> : null}
                </>
              ),
            },
            { header: t("fin.payee"), cell: (row) => (row.payee_user_id ? (people.get(row.payee_user_id) ?? `#${row.payee_user_id}`) : "—") },
            { header: t("kit.branch"), cell: (row) => branches.get(row.branch_id) ?? "—", hideSm: true },
            { header: t("kit.amount"), cell: (row) => <span className="font-medium">{f.money(row.amount)}</span> },
            {
              header: t("kit.status"),
              cell: (row) => (
                <>
                  {pill("payable", row.status)}
                  {row.paid_at ? <Muted>{`${f.date(row.paid_at)} · ${word("method", row.method)}`}</Muted> : null}
                </>
              ),
            },
            {
              header: t("kit.actions"),
              cell: (row) =>
                row.status === "open" ? (
                  <FormDialog
                    trigger={t("fin.pay")}
                    title={t("fin.pay")}
                    description={`${word("payableKind", row.kind)} · ${f.money(row.amount)}`}
                    path={`/api/v1/billing/payables/${row.id}/pay/`}
                    fields={[
                      { name: "method", label: t("kit.method"), kind: "select", required: true, options: enumChoices(t, "method", PAY_METHODS), value: "bank_transfer" },
                      { name: "reference", label: t("kit.reference"), kind: "text" },
                    ]}
                    submit={t("fin.pay")}
                    variant="accent"
                  />
                ) : null,
            },
          ]}
        />
      </Panel>

      <div className="grid gap-6 xl:grid-cols-2">
        <Panel title={t("fin.cash")}>
          <FilterBar filters={[{ name: "day", label: t("kit.date"), kind: "date" }]} />
          <DataTable
            caption={t("fin.cash")}
            rows={cash ?? []}
            rowKey={(row) => `${row.branch_id}-${row.method}`}
            empty={t("fin.noCash", { day: f.date(day) })}
            columns={[
              { header: t("kit.branch"), cell: (row) => (row.branch_id ? (branches.get(row.branch_id) ?? "—") : t("fin.online")) },
              { header: t("kit.method"), cell: (row) => word("method", row.method) },
              { header: t("fin.received"), cell: (row) => f.money(row.received) },
              { header: t("inv.refunded"), cell: (row) => f.money(row.refunded ?? "0") },
              { header: t("fin.net"), cell: (row) => <span className="font-medium">{f.money(row.net)}</span> },
            ]}
          />
          {cash?.length ? <p className="text-end text-sm font-semibold">{t("fin.netDay", { amount: f.money(cashTotal) })}</p> : null}
        </Panel>

        <Panel title={t("fin.plans")}>
          <DataTable
            caption={t("fin.plans")}
            rows={plans.rows}
            rowKey={(row) => row.id}
            empty={t("fin.noPlans")}
            columns={[
              { header: t("kit.customer"), cell: (row) => <CellLink href={`/staff/customers/${row.customer_user_id}`}>{people.get(row.customer_user_id) ?? `#${row.customer_user_id}`}</CellLink> },
              {
                header: t("fin.financed"),
                cell: (row) => (
                  <>
                    {f.money(row.financed)}
                    <Muted>
                      {t("fin.monthly", { amount: f.money(row.monthly_amount), months: row.months })} · {row.annual_rate_percent}%
                    </Muted>
                  </>
                ),
              },
              {
                header: t("fin.progress"),
                cell: (row) => {
                  const paid = row.installments.filter((i) => typeof i.invoice === "object" && i.invoice?.status === "paid").length;
                  return <span dir="ltr">{paid} / {row.installments.length}</span>;
                },
              },
              { header: t("kit.status"), cell: (row) => (t.has(`fin.planStatus.${row.status}`) ? t(`fin.planStatus.${row.status}`) : row.status) },
            ]}
          />
        </Panel>
      </div>

      <Panel title={t("fin.trial")}>
        <FilterBar filters={[{ name: "until", label: t("fin.until"), kind: "date" }]} />
        <DataTable
          caption={t("fin.trial")}
          rows={trialRows}
          rowKey={(row) => row.code}
          empty={t("kit.empty")}
          columns={[
            { header: t("fin.code"), cell: (row) => <span dir="ltr">{row.code}</span> },
            {
              header: t("fin.account"),
              cell: (row) => (
                <>
                  {ar ? row.name_ar : row.name_en}
                  <Muted>{word("accountType", row.type)}</Muted>
                </>
              ),
            },
            { header: t("fin.debit"), cell: (row) => f.money(row.debit) },
            { header: t("fin.credit"), cell: (row) => f.money(row.credit) },
            { header: t("fin.balance"), cell: (row) => <span className="font-medium">{f.money(row.balance)}</span> },
          ]}
        />
        <p className="text-end text-sm text-muted-foreground">
          {t("fin.totals", { debit: f.money(sum(trialRows, "debit")), credit: f.money(sum(trialRows, "credit")) })}
        </p>
      </Panel>
    </div>
  );
}
