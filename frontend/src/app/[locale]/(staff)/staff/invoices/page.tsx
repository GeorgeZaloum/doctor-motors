import type { Metadata } from "next";

import { LoadError, PageHeader } from "@/components/account/bits";
import { FilterBar, FormDialog } from "@/components/staff/kit";
import { CellLink, DataTable, Muted, Pager } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import { branchChoices, enumChoices, statusChoices } from "@/lib/staff/choices";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { branchNames, customerNames, type SearchParams, staffList } from "@/lib/staff/server";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "inv.title");

interface InvoiceRow {
  id: number;
  number: string;
  kind: string;
  status: string;
  customer_user_id: number;
  branch_id: number;
  source_type: string;
  issue_date: string;
  due_date: string | null;
  total: string;
  amount_paid: string;
  balance: string;
}

const STATUSES = ["issued", "partially_paid", "paid", "overdue", "void", "refunded"] as const;
const KINDS = ["sale", "reservation_deposit", "down_payment", "installment", "rental", "security_deposit", "rental_charges", "other"] as const;
const LINE_KINDS = ["fee", "damage", "fuel", "extra", "insurance", "vehicle", "other"] as const;

/** Every invoice the system issued (sales, deposits, rentals, installments) plus manual ones from the accountant. */
export default async function InvoicesPage({ searchParams, ...props }: LocaleParams & { searchParams: Promise<SearchParams> }) {
  const { t, f, ar, pill, pager, may, word, session } = await staffPage(props, "/staff/invoices", "invoices");
  const search = await searchParams;
  const [list, branches, branchOptions] = await Promise.all([
    staffList<InvoiceRow>("billing/invoices/", search, ["status", "kind", "search", "branch_id", "since", "until"]),
    branchNames(ar),
    branchChoices(ar),
  ]);
  const people = await customerNames(list.rows.map((row) => row.customer_user_id), may("seeCustomers"));
  return (
    <div className="grid gap-6">
      <PageHeader
        title={t("inv.title")}
        subtitle={t("inv.subtitle")}
        action={
          may("handleMoney") ? (
            <FormDialog
              trigger={t("inv.add")}
              title={t("inv.add")}
              description={t("inv.addHelp")}
              path="/api/v1/billing/invoices/"
              variant="accent"
              go="/staff/invoices/{id}"
              transform="lines"
              fields={[
                { name: "customer_user_id", label: t("book.customerNo"), kind: "number", required: true },
                { name: "branch_id", label: t("kit.branch"), kind: "select", required: true, integer: true, options: branchOptions, value: session.branchId ? String(session.branchId) : "" },
                { name: "line_kind", label: t("kit.kind"), kind: "select", required: true, options: enumChoices(t, "lineKind", LINE_KINDS), value: "fee" },
                { name: "description", label: t("inv.description"), kind: "text", required: true },
                { name: "unit_price", label: t("kit.price"), kind: "money", required: true },
                { name: "quantity", label: t("inv.qty"), kind: "money", value: "1" },
                { name: "due_date", label: t("inv.due"), kind: "date" },
                { name: "notes", label: t("kit.notes"), kind: "textarea" },
              ]}
              submit={t("kit.create")}
            />
          ) : null
        }
      />
      <FilterBar
        filters={[
          { name: "search", label: t("inv.search"), kind: "search" },
          { name: "status", label: t("kit.status"), kind: "select", options: statusChoices(t, "invoice", STATUSES) },
          { name: "kind", label: t("kit.kind"), kind: "select", options: enumChoices(t, "invoiceKind", KINDS) },
          { name: "since", label: t("kit.from"), kind: "date" },
          { name: "until", label: t("kit.to"), kind: "date" },
        ]}
      />
      {!list.ok ? (
        <LoadError>{t("kit.loadError")}</LoadError>
      ) : (
        <>
          <DataTable
            caption={t("inv.title")}
            rows={list.rows}
            rowKey={(row) => row.id}
            empty={t("inv.empty")}
            columns={[
              {
                header: t("inv.number"),
                cell: (row) => (
                  <>
                    <CellLink href={`/staff/invoices/${row.id}`}>
                      <span dir="ltr">{row.number}</span>
                    </CellLink>
                    <Muted>{word("invoiceKind", row.kind)}</Muted>
                  </>
                ),
              },
              {
                header: t("kit.customer"),
                cell: (row) => <CellLink href={`/staff/customers/${row.customer_user_id}`}>{people.get(row.customer_user_id) ?? `#${row.customer_user_id}`}</CellLink>,
              },
              { header: t("kit.branch"), cell: (row) => branches.get(row.branch_id) ?? "—", hideSm: true },
              {
                header: t("kit.date"),
                cell: (row) => (
                  <>
                    {f.date(row.issue_date)}
                    {row.due_date ? <Muted>{t("inv.dueOn", { date: f.date(row.due_date) })}</Muted> : null}
                  </>
                ),
                hideSm: true,
              },
              { header: t("kit.total"), cell: (row) => f.money(row.total) },
              { header: t("inv.balance"), cell: (row) => <span className={Number(row.balance) > 0 ? "font-semibold" : ""}>{f.money(row.balance)}</span> },
              { header: t("kit.status"), cell: (row) => pill("invoice", row.status) },
            ]}
          />
          <Pager pagination={list.pagination} search={search} base="/staff/invoices" labels={pager} />
        </>
      )}
    </div>
  );
}
