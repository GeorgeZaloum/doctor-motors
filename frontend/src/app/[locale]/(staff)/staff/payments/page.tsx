import type { Metadata } from "next";

import { LoadError, PageHeader } from "@/components/account/bits";
import { FilterBar } from "@/components/staff/kit";
import { CellLink, DataTable, Muted, Pager } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import { enumChoices, statusChoices } from "@/lib/staff/choices";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { branchNames, type SearchParams, staffList } from "@/lib/staff/server";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "pay.title");

interface PaymentRow {
  id: number;
  invoice_id: number;
  invoice_number: string;
  amount: string;
  method: string;
  status: string;
  receipt_number: string;
  reference: string;
  branch_id: number;
  succeeded_at: string | null;
  failure_reason: string;
  amount_refunded: string;
  created_at: string;
}

/** Every payment received (online card, cash, transfer, card machine, cheque) with its receipt and refunds. */
export default async function PaymentsPage({ searchParams, ...props }: LocaleParams & { searchParams: Promise<SearchParams> }) {
  const { t, f, ar, pill, pager, word } = await staffPage(props, "/staff/payments", "payments");
  const search = await searchParams;
  const [list, branches] = await Promise.all([staffList<PaymentRow>("billing/payments/", search, ["method", "status", "since", "until"]), branchNames(ar)]);
  return (
    <div className="grid gap-6">
      <PageHeader title={t("pay.title")} subtitle={t("pay.subtitle")} />
      <FilterBar
        filters={[
          { name: "method", label: t("kit.method"), kind: "select", options: enumChoices(t, "method", ["online_card", "cash", "bank_transfer", "pos_card", "cheque"]) },
          { name: "status", label: t("kit.status"), kind: "select", options: statusChoices(t, "payment", ["pending", "succeeded", "failed"]) },
          { name: "since", label: t("kit.from"), kind: "date" },
          { name: "until", label: t("kit.to"), kind: "date" },
        ]}
      />
      {!list.ok ? (
        <LoadError>{t("kit.loadError")}</LoadError>
      ) : (
        <>
          <DataTable
            caption={t("pay.title")}
            rows={list.rows}
            rowKey={(row) => row.id}
            empty={t("pay.empty")}
            columns={[
              {
                header: t("kit.date"),
                cell: (row) => (
                  <>
                    {f.dateTime(row.succeeded_at ?? row.created_at)}
                    {row.receipt_number ? <Muted>{row.receipt_number}</Muted> : null}
                  </>
                ),
              },
              {
                header: t("inv.number"),
                cell: (row) => (
                  <CellLink href={`/staff/invoices/${row.invoice_id}`}>
                    <span dir="ltr">{row.invoice_number}</span>
                  </CellLink>
                ),
              },
              { header: t("kit.method"), cell: (row) => word("method", row.method) },
              { header: t("kit.branch"), cell: (row) => branches.get(row.branch_id) ?? "—", hideSm: true },
              {
                header: t("kit.amount"),
                cell: (row) => (
                  <>
                    <span className="font-medium">{f.money(row.amount)}</span>
                    {Number(row.amount_refunded) > 0 ? (
                      <Muted>
                        {t("inv.refunded")} {f.money(row.amount_refunded)}
                      </Muted>
                    ) : null}
                  </>
                ),
              },
              {
                header: t("kit.status"),
                cell: (row) => (
                  <>
                    {pill("payment", row.status)}
                    {row.failure_reason ? <Muted>{row.failure_reason}</Muted> : null}
                  </>
                ),
              },
            ]}
          />
          <Pager pagination={list.pagination} search={search} base="/staff/payments" labels={pager} />
        </>
      )}
    </div>
  );
}
