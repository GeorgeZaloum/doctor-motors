import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { LoadError, PageHeader } from "@/components/account/bits";
import { FormDialog } from "@/components/staff/kit";
import { BackLink, CellLink, DataTable, Details, Muted, Panel, Toolbar } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import { enumChoices, PAY_METHODS } from "@/lib/staff/choices";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { branchNames, customerNames, staffGetOr404 } from "@/lib/staff/server";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "inv.title");

interface Payment {
  id: number;
  amount: string;
  method: string;
  status: string;
  receipt_number: string;
  reference: string;
  succeeded_at: string | null;
  failure_reason: string;
  amount_refunded: string;
  created_at: string;
  refunds: { id: number; amount: string; reason: string; status: string; created_at: string }[];
}

interface Invoice {
  id: number;
  number: string;
  kind: string;
  status: string;
  customer_user_id: number;
  branch_id: number;
  source_type: string;
  source_id: number | null;
  currency: string;
  issue_date: string;
  due_date: string | null;
  total: string;
  amount_paid: string;
  amount_refunded: string;
  balance: string;
  paid_at: string | null;
  notes: string;
  void_reason: string;
  voided_at: string | null;
  lines: { kind: string; description_ar: string; description_en: string; quantity: string; unit_price: string; amount: string }[];
  payments: Payment[];
}

const SOURCE_LINK: Record<string, string> = { sale_deal: "/staff/deals/", rental_booking: "/staff/bookings", sell_request: "/staff/buying/" };

/** One invoice: its lines, the payments against it (with refunds), and the accountant's actions. */
export default async function InvoicePage(props: { params: Promise<{ locale: string; id: string }> }) {
  const id = Number((await props.params).id);
  if (!Number.isInteger(id) || id <= 0) notFound();
  const { t, f, ar, pill, may, word } = await staffPage(props, `/staff/invoices/${id}`, "invoices");
  const invoice = await staffGetOr404<Invoice>(`billing/invoices/${id}/`);
  if (!invoice) return <LoadError>{t("kit.loadError")}</LoadError>;
  const [people, branches] = await Promise.all([customerNames([invoice.customer_user_id], may("seeCustomers")), branchNames(ar)]);
  const money = may("handleMoney");
  const open = ["issued", "partially_paid", "overdue"].includes(invoice.status);
  const sourceHref = invoice.source_type && SOURCE_LINK[invoice.source_type];

  return (
    <div className="grid gap-6">
      <BackLink href="/staff/invoices">{t("inv.title")}</BackLink>
      <PageHeader
        title={
          <span className="flex flex-wrap items-center gap-3">
            <span dir="ltr">{invoice.number}</span> {pill("invoice", invoice.status)}
          </span>
        }
        subtitle={word("invoiceKind", invoice.kind)}
        action={
          money ? (
            <Toolbar>
              {open && Number(invoice.balance) > 0 ? (
                <FormDialog
                  trigger={t("inv.record")}
                  title={t("inv.record")}
                  description={t("inv.recordHelp")}
                  path={`/api/v1/billing/invoices/${invoice.id}/payments/`}
                  fields={[
                    { name: "amount", label: t("kit.amount"), kind: "money", required: true, value: invoice.balance },
                    { name: "method", label: t("kit.method"), kind: "select", required: true, options: enumChoices(t, "method", PAY_METHODS), value: "cash" },
                    { name: "reference", label: t("kit.reference"), kind: "text" },
                  ]}
                  submit={t("inv.record")}
                  variant="accent"
                />
              ) : null}
              {open && Number(invoice.amount_paid) === 0 ? (
                <FormDialog
                  trigger={t("inv.void")}
                  title={t("inv.void")}
                  description={t("inv.voidHelp")}
                  path={`/api/v1/billing/invoices/${invoice.id}/void/`}
                  fields={[{ name: "reason", label: t("kit.reason"), kind: "text", required: true }]}
                  submit={t("inv.void")}
                  variant="ghost"
                />
              ) : null}
            </Toolbar>
          ) : null
        }
      />

      <Panel title={t("kit.details")}>
        <Details
          items={[
            { label: t("kit.customer"), value: <CellLink href={`/staff/customers/${invoice.customer_user_id}`}>{people.get(invoice.customer_user_id) ?? `#${invoice.customer_user_id}`}</CellLink> },
            { label: t("kit.branch"), value: branches.get(invoice.branch_id) ?? "—" },
            { label: t("inv.issued"), value: f.date(invoice.issue_date) },
            { label: t("inv.due"), value: invoice.due_date ? f.date(invoice.due_date) : "—" },
            { label: t("kit.total"), value: f.money(invoice.total, invoice.currency) },
            { label: t("inv.paid"), value: f.money(invoice.amount_paid, invoice.currency) },
            { label: t("inv.refunded"), value: f.money(invoice.amount_refunded, invoice.currency) },
            { label: t("inv.balance"), value: <strong>{f.money(invoice.balance, invoice.currency)}</strong> },
            {
              label: t("inv.source"),
              value: sourceHref ? (
                <CellLink href={sourceHref.endsWith("/") ? `${sourceHref}${invoice.source_id}` : sourceHref}>{t("kit.open")}</CellLink>
              ) : (
                invoice.source_type || "—"
              ),
            },
          ]}
        />
        {invoice.notes ? <p className="rounded-lg bg-surface-2 p-3 text-sm">{invoice.notes}</p> : null}
        {invoice.void_reason ? (
          <p className="rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-sm">
            {t("inv.voided")}: {invoice.void_reason}
          </p>
        ) : null}
      </Panel>

      <Panel title={t("inv.lines")}>
        <DataTable
          caption={t("inv.lines")}
          rows={invoice.lines}
          rowKey={(row) => `${row.kind}-${row.description_en}-${row.amount}`}
          empty={t("kit.empty")}
          columns={[
            { header: t("inv.description"), cell: (row) => (ar ? row.description_ar : row.description_en) },
            { header: t("inv.qty"), cell: (row) => <span dir="ltr">{Number(row.quantity)}</span> },
            { header: t("kit.price"), cell: (row) => f.money(row.unit_price, invoice.currency) },
            { header: t("kit.amount"), cell: (row) => <span className="font-medium">{f.money(row.amount, invoice.currency)}</span> },
          ]}
        />
      </Panel>

      <Panel title={t("pay.title")}>
        <DataTable
          caption={t("pay.title")}
          rows={invoice.payments}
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
            { header: t("kit.method"), cell: (row) => word("method", row.method) },
            {
              header: t("kit.amount"),
              cell: (row) => (
                <>
                  {f.money(row.amount, invoice.currency)}
                  {row.refunds.map((refund) => (
                    <Muted key={refund.id}>
                      − {f.money(refund.amount, invoice.currency)} · {refund.reason}
                    </Muted>
                  ))}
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
            {
              header: t("kit.actions"),
              cell: (row) =>
                money && row.status === "succeeded" && Number(row.amount) > Number(row.amount_refunded) ? (
                  <FormDialog
                    trigger={t("pay.refund")}
                    title={t("pay.refund")}
                    description={t("pay.refundHelp")}
                    path={`/api/v1/billing/payments/${row.id}/refund/`}
                    fields={[
                      { name: "amount", label: t("kit.amount"), kind: "money", required: true, value: String(Number(row.amount) - Number(row.amount_refunded)) },
                      { name: "reason", label: t("kit.reason"), kind: "text", required: true },
                    ]}
                    submit={t("pay.refund")}
                    variant="ghost"
                  />
                ) : null,
            },
          ]}
        />
      </Panel>
    </div>
  );
}
