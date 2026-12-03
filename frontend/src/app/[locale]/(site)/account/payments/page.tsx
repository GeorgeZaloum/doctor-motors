import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { EmptyState, Facts, LoadError, PageHeader, Section, StatusPill } from "@/components/account/bits";
import { CheckoutReturn, PayButton } from "@/components/account/payments";
import { Pager, pageFrom } from "@/components/ui/pager";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { serverFormat } from "@/lib/account/format";
import { ACCOUNT_PAGE_SIZE, accountList, accountRead } from "@/lib/account/server";
import { INVOICE_TONE, isPayable } from "@/lib/account/status";
import type { components } from "@/lib/api/schema";
import { first, type Search } from "@/lib/auth/search";

type Schemas = components["schemas"];
type Invoice = Schemas["InvoiceSummary"];

export async function generateMetadata(props: LocaleParams): Promise<Metadata> {
  const t = await getTranslations({ locale: await resolveLocale(props), namespace: "Account.payments" });
  return { title: t("title"), robots: { index: false } };
}

export default async function PaymentsPage({ searchParams, ...props }: LocaleParams & { searchParams: Search }) {
  const locale = await resolveLocale(props);
  const t = await getTranslations({ locale, namespace: "Account.payments" });
  const search = await searchParams;
  const paymentId = Number(first(search.payment, 12)) || null;

  const pager = await getTranslations({ locale, namespace: "Account.pager" });
  const labels = { previous: pager("previous"), next: pager("next"), page: pager("page") };
  const paged = { search, base: "/account/payments", pageSize: ACCOUNT_PAGE_SIZE, labels };

  // Three lists, each paged on its own: bills still to pay (soonest first), every bill, and the receipts.
  const [dueList, history, plans, receipts] = await Promise.all([
    accountList<Invoice>("billing/me/invoices/?open=true", pageFrom(search, "due")),
    accountList<Invoice>("billing/me/invoices/", pageFrom(search, "bills")),
    accountRead<Schemas["Plan"][]>("billing/me/installment-plans/"),
    accountList<Schemas["Payment"]>("billing/me/payments/", pageFrom(search, "receipts")),
  ]);
  const f = await serverFormat(locale);

  if (!dueList || !history) return <LoadError>{t("down")}</LoadError>;
  const due = dueList.rows.filter(isPayable);
  const invoices = history.rows;
  const payments = receipts?.rows;

  return (
    <div className="grid gap-10">
      <PageHeader title={t("title")} subtitle={t("subtitle")} />
      <CheckoutReturn checkout={first(search.checkout, 16)} paymentId={paymentId} />

      <Section title={t("due")} id="due">
        {due.length ? (
          <ul className="grid gap-3">
            {due.map((invoice) => (
              <li key={invoice.id} className="grid gap-4 rounded-2xl border border-border bg-surface p-5 shadow-sm sm:grid-cols-[minmax(0,1fr)_auto] sm:items-center">
                <div className="grid gap-3">
                  <div className="flex flex-wrap items-center gap-3">
                    <span className="font-semibold">{t(`kinds.${invoice.kind}`)}</span>
                    <StatusPill tone={INVOICE_TONE[invoice.status ?? "issued"]}>{t(`statuses.${invoice.status ?? "issued"}`)}</StatusPill>
                  </div>
                  <Facts
                    items={[
                      { label: t("number"), value: <span dir="ltr">{invoice.number}</span> },
                      { label: t("dueDate"), value: f.date(invoice.due_date) },
                      { label: t("balance"), value: <span dir="ltr">{f.money(invoice.balance, invoice.currency)}</span> },
                    ]}
                  />
                </div>
                <PayButton invoiceId={invoice.id} returnTo="/account/payments" label={t("pay")} />
              </li>
            ))}
            <Pager pagination={dueList.pagination} param="due" hash="due" {...paged} />
          </ul>
        ) : (
          <EmptyState>{t("nothingDue")}</EmptyState>
        )}
      </Section>

      {plans?.length ? (
        <Section title={t("plans")} id="plans">
          <ul className="grid gap-3">
            {plans.map((plan) => {
              const paid = plan.installments.filter((row) => row.invoice.status === "paid").length;
              const next = plan.installments.find((row) => row.invoice.status !== "paid" && row.invoice.status !== "void");
              return (
                <li key={plan.id} className="grid gap-4 rounded-2xl border border-border bg-surface p-5 shadow-sm">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <span className="font-semibold">{t("planTitle", { months: plan.months })}</span>
                    <StatusPill tone={plan.status === "completed" ? "success" : plan.status === "cancelled" ? "neutral" : "info"}>
                      {t(`planStatus.${plan.status ?? "active"}`)}
                    </StatusPill>
                  </div>
                  <div
                    className="h-2 overflow-hidden rounded-full bg-surface-2"
                    role="progressbar"
                    aria-valuemin={0}
                    aria-valuemax={plan.months}
                    aria-valuenow={paid}
                    aria-label={t("progress", { paid, months: plan.months })}
                  >
                    <div className="h-full rounded-full bg-accent" style={{ width: `${(paid / Math.max(plan.months, 1)) * 100}%` }} />
                  </div>
                  <Facts
                    items={[
                      { label: t("monthly"), value: <span dir="ltr">{f.money(plan.monthly_amount)}</span> },
                      { label: t("progressLabel"), value: t("progress", { paid, months: plan.months }) },
                      { label: t("nextDue"), value: next ? f.date(next.due_date) : "—" },
                    ]}
                  />
                </li>
              );
            })}
          </ul>
        </Section>
      ) : null}

      <Section title={t("history")} id="history">
        {invoices.length ? (
          <div className="overflow-x-auto rounded-2xl border border-border bg-surface">
            <table className="w-full min-w-[36rem] text-sm">
              <thead className="bg-surface-2 text-start text-xs text-muted-foreground">
                <tr>
                  <th scope="col" className="px-4 py-3 text-start font-medium">{t("number")}</th>
                  <th scope="col" className="px-4 py-3 text-start font-medium">{t("kind")}</th>
                  <th scope="col" className="px-4 py-3 text-start font-medium">{t("issued")}</th>
                  <th scope="col" className="px-4 py-3 text-end font-medium">{t("total")}</th>
                  <th scope="col" className="px-4 py-3 text-start font-medium">{t("status")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {invoices.map((invoice) => (
                  <tr key={invoice.id}>
                    <td className="px-4 py-3 font-mono text-xs" dir="ltr">{invoice.number}</td>
                    <td className="px-4 py-3">{t(`kinds.${invoice.kind}`)}</td>
                    <td className="px-4 py-3 text-muted-foreground">{f.date(invoice.issue_date)}</td>
                    <td className="px-4 py-3 text-end font-medium" dir="ltr">{f.money(invoice.total, invoice.currency)}</td>
                    <td className="px-4 py-3">
                      <StatusPill tone={INVOICE_TONE[invoice.status ?? "issued"]}>{t(`statuses.${invoice.status ?? "issued"}`)}</StatusPill>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <Pager pagination={history.pagination} param="bills" hash="history" className="px-4 pb-4" {...paged} />
          </div>
        ) : (
          <EmptyState>{t("noInvoices")}</EmptyState>
        )}
      </Section>

      {payments?.length ? (
        <Section title={t("receipts")} id="receipts">
          <ul className="grid gap-2">
            {payments.map((payment) => (
              <li key={payment.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 rounded-xl border border-border bg-surface px-4 py-3 text-sm">
                <span className="font-medium" dir="ltr">{f.money(payment.amount)}</span>
                <span className="text-muted-foreground">{t(`methods.${payment.method}`)}</span>
                <span className="text-muted-foreground">{f.dateTime(payment.succeeded_at ?? payment.created_at)}</span>
                {payment.receipt_number ? <span className="font-mono text-xs text-muted-foreground" dir="ltr">{payment.receipt_number}</span> : null}
                <span className="ms-auto">
                  <StatusPill tone={payment.status === "succeeded" ? "success" : payment.status === "failed" ? "danger" : "warning"}>
                    {t(`paymentStatus.${payment.status ?? "pending"}`)}
                  </StatusPill>
                </span>
              </li>
            ))}
            <Pager pagination={receipts?.pagination ?? null} param="receipts" hash="receipts" {...paged} />
          </ul>
        </Section>
      ) : null}
    </div>
  );
}
