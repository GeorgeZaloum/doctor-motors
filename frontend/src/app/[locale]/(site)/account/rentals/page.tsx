import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { EmptyState, Facts, ItemCard, LoadError, PageHeader, StatusPill } from "@/components/account/bits";
import { CheckoutReturn, PayButton } from "@/components/account/payments";
import { RecordAction } from "@/components/account/record-action";
import { buttonVariants } from "@/components/ui/button";
import { Pager, pageFrom } from "@/components/ui/pager";
import { Link } from "@/i18n/navigation";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { serverFormat } from "@/lib/account/format";
import { ACCOUNT_PAGE_SIZE, accountInvoices, accountList, renderedAt } from "@/lib/account/server";
import { BOOKING_TONE, isPayable } from "@/lib/account/status";
import type { components } from "@/lib/api/schema";
import { first, type Search } from "@/lib/auth/search";
import { getBranches, getFleet } from "@/lib/public-api";

type Schemas = components["schemas"];

export async function generateMetadata(props: LocaleParams): Promise<Metadata> {
  const t = await getTranslations({ locale: await resolveLocale(props), namespace: "Account.rentals" });
  return { title: t("title"), robots: { index: false } };
}

export default async function RentalsPage({ searchParams, ...props }: LocaleParams & { searchParams: Search }) {
  const locale = await resolveLocale(props);
  const ar = locale === "ar";
  const t = await getTranslations({ locale, namespace: "Account.rentals" });
  const pager = await getTranslations({ locale, namespace: "Account.pager" });
  const search = await searchParams;

  const [list, fleet, branches] = await Promise.all([
    accountList<Schemas["Booking"]>("rentals/me/bookings/", pageFrom(search)),
    getFleet(),
    getBranches(),
  ]);
  if (!list) return <LoadError>{t("down")}</LoadError>;
  const bookings = list.rows;
  // Only the bills of the bookings on this page, in one request.
  const invoice = await accountInvoices<Schemas["InvoiceSummary"]>(
    bookings.flatMap((b) => [b.invoice_id, b.deposit_invoice_id, b.charges_invoice_id]),
  );
  const f = await serverFormat(locale);
  const carName = new Map((fleet ?? []).map((car) => [car.vehicle_id, ar ? car.title_ar : car.title_en]));
  const branchName = new Map((branches ?? []).map((b) => [b.id, ar ? b.name_ar : b.name_en]));
  const now = renderedAt();

  return (
    <div className="grid gap-8">
      <PageHeader
        title={t("title")}
        subtitle={t("subtitle")}
        action={
          <Link href="/rent" className={buttonVariants({ variant: "outline", className: undefined })}>
            {t("new")}
          </Link>
        }
      />
      <CheckoutReturn checkout={first(search.checkout, 16)} paymentId={Number(first(search.payment, 12)) || null} />
      {bookings.length ? (
        <div className="grid gap-4">
          {bookings.map((b) => {
            const status = b.status ?? "pending_payment";
            const rentBill = b.invoice_id ? invoice.get(b.invoice_id) : undefined;
            const depositBill = b.deposit_invoice_id ? invoice.get(b.deposit_invoice_id) : undefined;
            const chargesBill = b.charges_invoice_id ? invoice.get(b.charges_invoice_id) : undefined;
            const notStarted = new Date(b.pickup_at).getTime() > now;
            return (
              <ItemCard
                key={b.id}
                fallbackTitle={carName.get(b.vehicle_id) ?? t("car", { id: b.vehicle_id })}
                status={<StatusPill tone={BOOKING_TONE[status]}>{t(`statuses.${status}`)}</StatusPill>}
                actions={
                  <>
                    {status === "pending_payment" && rentBill && isPayable(rentBill) ? (
                      <PayButton invoiceId={rentBill.id} returnTo="/account/rentals" size="sm" label={t("payRental")} />
                    ) : null}
                    {(status === "confirmed" || status === "pending_payment") && depositBill && isPayable(depositBill) ? (
                      <PayButton invoiceId={depositBill.id} returnTo="/account/rentals" size="sm" label={t("payDeposit")} />
                    ) : null}
                    {chargesBill && isPayable(chargesBill) ? (
                      <PayButton invoiceId={chargesBill.id} returnTo="/account/rentals" size="sm" label={t("payCharges")} />
                    ) : null}
                    {(status === "pending_payment" || status === "confirmed") && notStarted ? (
                      <RecordAction action="cancelBooking" id={b.id} label={t("cancel")} confirm={t("confirmCancel")} variant="ghost" />
                    ) : null}
                  </>
                }
              >
                <Facts
                  items={[
                    { label: t("pickup"), value: `${f.dateTime(b.pickup_at)} · ${branchName.get(b.pickup_branch_id) ?? ""}` },
                    { label: t("return"), value: `${f.dateTime(b.return_at)} · ${branchName.get(b.return_branch_id) ?? ""}` },
                    {
                      label: t("days"),
                      value: b.unlimited_km ? t("daysUnlimited", { days: b.days }) : t("daysValue", { days: b.days, km: f.number(b.km_included) }),
                    },
                    {
                      label: t("fuel"),
                      value:
                        b.fuel_policy === "prepaid"
                          ? t("fuelPrepaid")
                          : b.fuel_fee_per_eighth
                            ? t("fuelFull", { fee: f.money(b.fuel_fee_per_eighth, rentBill?.currency) })
                            : t("fuelFullPlain"),
                    },
                    { label: t("total"), value: <span dir="ltr">{f.money(b.total, rentBill?.currency)}</span> },
                    {
                      label: t("deposit"),
                      value: (
                        <span>
                          <span dir="ltr">{f.money(b.deposit, depositBill?.currency)}</span>
                          {depositBill ? <span className="text-muted-foreground"> · {t(`depositState.${depositBill.status === "paid" ? "paid" : depositBill.status === "refunded" ? "refunded" : "due"}`)}</span> : null}
                        </span>
                      ),
                    },
                  ]}
                />
                {status === "pending_payment" ? <p className="mt-3 text-sm">{t("payBy", { when: f.dateTime(b.pay_by) })}</p> : null}
                {status === "confirmed" ? <p className="mt-3 text-sm">{t("confirmedHint")}</p> : null}
                {b.charges.length ? (
                  <ul className="mt-3 grid gap-1 text-sm">
                    {b.charges.map((charge, index) => (
                      <li key={index} className="flex justify-between gap-3">
                        <span>{t(`charges.${charge.kind}`)}{charge.description ? ` — ${charge.description}` : ""}</span>
                        <span dir="ltr">{f.money(charge.amount)}</span>
                      </li>
                    ))}
                  </ul>
                ) : null}
              </ItemCard>
            );
          })}
          <Pager
            pagination={list.pagination}
            search={search}
            base="/account/rentals"
            pageSize={ACCOUNT_PAGE_SIZE}
            labels={{ previous: pager("previous"), next: pager("next"), page: pager("page") }}
          />
        </div>
      ) : (
        <EmptyState
          action={
            <Link href="/rent" className={buttonVariants({ variant: "accent", className: undefined })}>
              {t("new")}
            </Link>
          }
        >
          {t("empty")}
        </EmptyState>
      )}
    </div>
  );
}
