import { Check } from "lucide-react";
import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { EmptyState, Facts, ItemCard, LoadError, PageHeader, StatusPill } from "@/components/account/bits";
import { ContractSign } from "@/components/account/contract-sign";
import { CheckoutReturn, PayButton } from "@/components/account/payments";
import { Pager, pageFrom } from "@/components/ui/pager";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { serverFormat } from "@/lib/account/format";
import { ACCOUNT_PAGE_SIZE, accountInvoices, accountList, carRefs } from "@/lib/account/server";
import { DEAL_TONE, isPayable } from "@/lib/account/status";
import type { components } from "@/lib/api/schema";
import { first, type Search } from "@/lib/auth/search";
import { cn } from "@/lib/utils";

type Schemas = components["schemas"];

/** The customer's side of a sale, in order. A cancelled deal shows no steps. */
const STEPS = ["pending_approval", "awaiting_signature", "awaiting_payment", "paid", "delivered"] as const;

export async function generateMetadata(props: LocaleParams): Promise<Metadata> {
  const t = await getTranslations({ locale: await resolveLocale(props), namespace: "Account.purchases" });
  return { title: t("title"), robots: { index: false } };
}

export default async function PurchasesPage({ searchParams, ...props }: LocaleParams & { searchParams: Search }) {
  const locale = await resolveLocale(props);
  const ar = locale === "ar";
  const t = await getTranslations({ locale, namespace: "Account.purchases" });
  const pager = await getTranslations({ locale, namespace: "Account.pager" });
  const search = await searchParams;

  const list = await accountList<Schemas["CustomerDeal"]>("sales/me/deals/", pageFrom(search));
  if (!list) return <LoadError>{t("down")}</LoadError>;
  const deals = list.rows;
  const [f, cars, invoice] = await Promise.all([
    serverFormat(locale),
    carRefs(deals.map((d) => d.vehicle_id), ar),
    accountInvoices<Schemas["InvoiceSummary"]>(deals.map((d) => d.invoice_id)),
  ]);

  return (
    <div className="grid gap-8">
      <PageHeader title={t("title")} subtitle={t("subtitle")} />
      <CheckoutReturn checkout={first(search.checkout, 16)} paymentId={Number(first(search.payment, 12)) || null} />
      {deals.length ? (
        <div className="grid gap-4">
          {deals.map((deal) => {
            const status = deal.status ?? "draft";
            const bill = deal.invoice_id ? invoice.get(deal.invoice_id) : undefined;
            const step = STEPS.indexOf(status as (typeof STEPS)[number]);
            const contract = ar ? deal.contract_ar : deal.contract_en;
            return (
              <ItemCard
                key={deal.id}
                car={cars.get(deal.vehicle_id)}
                fallbackTitle={t("car", { id: deal.vehicle_id })}
                status={<StatusPill tone={DEAL_TONE[status]}>{t(`statuses.${status}`)}</StatusPill>}
                actions={
                  <>
                    {status === "awaiting_signature" && contract && deal.contract_sha256 ? (
                      <ContractSign dealId={deal.id} text={contract} sha256={deal.contract_sha256} />
                    ) : null}
                    {status === "awaiting_payment" && bill && isPayable(bill) ? (
                      <PayButton
                        invoiceId={bill.id}
                        returnTo="/account/purchases"
                        size="sm"
                        label={deal.payment_type === "installments" ? t("payDown") : t("payFull")}
                      />
                    ) : null}
                  </>
                }
              >
                {status !== "cancelled" && status !== "draft" ? (
                  <ol className="mb-4 flex flex-wrap gap-x-1 gap-y-2" aria-label={t("progress")}>
                    {STEPS.map((name, index) => (
                      <li
                        key={name}
                        aria-current={index === step ? "step" : undefined}
                        className={cn(
                          "inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs",
                          index < step && "bg-success/10 text-success",
                          index === step && "bg-accent/12 font-semibold text-accent-text",
                          index > step && "text-muted-foreground",
                        )}
                      >
                        {index < step ? <Check className="size-3.5" aria-hidden /> : <span aria-hidden>{index + 1}</span>}
                        {t(`steps.${name}`)}
                      </li>
                    ))}
                  </ol>
                ) : null}
                <Facts
                  items={[
                    { label: t("listPrice"), value: <span dir="ltr">{f.money(deal.list_price)}</span> },
                    ...(Number(deal.discount_total ?? 0) > 0
                      ? [{ label: t("discount"), value: <span dir="ltr">−{f.money(deal.discount_total)}</span> }]
                      : []),
                    ...(Number(deal.trade_in_amount ?? 0) > 0
                      ? [{ label: t("tradeIn"), value: <span dir="ltr">−{f.money(deal.trade_in_amount)}</span> }]
                      : []),
                    ...(Number(deal.deposit_credit ?? 0) > 0
                      ? [{ label: t("depositCredit"), value: <span dir="ltr">−{f.money(deal.deposit_credit)}</span> }]
                      : []),
                    { label: t("final"), value: <span dir="ltr">{f.money(deal.final_amount ?? deal.agreed_price)}</span> },
                    {
                      label: t("payment"),
                      value:
                        deal.payment_type === "installments"
                          ? t("installments", { months: deal.months ?? 0, down: f.money(deal.down_payment ?? 0) })
                          : t("full"),
                    },
                  ]}
                />
                {status === "pending_approval" ? <p className="mt-3 text-sm">{t("approvalHint")}</p> : null}
                {status === "paid" ? <p className="mt-3 text-sm">{t("paidHint")}</p> : null}
                {status === "cancelled" && deal.cancel_reason ? <p className="mt-3 text-sm">{deal.cancel_reason}</p> : null}
              </ItemCard>
            );
          })}
          <Pager
            pagination={list.pagination}
            search={search}
            base="/account/purchases"
            pageSize={ACCOUNT_PAGE_SIZE}
            labels={{ previous: pager("previous"), next: pager("next"), page: pager("page") }}
          />
        </div>
      ) : (
        <EmptyState>{t("empty")}</EmptyState>
      )}
    </div>
  );
}
