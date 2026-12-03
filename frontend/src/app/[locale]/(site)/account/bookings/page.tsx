import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { EmptyState, Facts, ItemCard, LoadError, PageHeader, Section, StatusPill } from "@/components/account/bits";
import { CheckoutReturn, PayButton } from "@/components/account/payments";
import { RecordAction } from "@/components/account/record-action";
import { buttonVariants } from "@/components/ui/button";
import { Pager, pageFrom } from "@/components/ui/pager";
import { Link } from "@/i18n/navigation";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { serverFormat } from "@/lib/account/format";
import { ACCOUNT_PAGE_SIZE, accountInvoices, accountList, accountRead, carRefs, renderedAt } from "@/lib/account/server";
import { DRIVE_TONE, isPayable, RESERVATION_TONE } from "@/lib/account/status";
import type { components } from "@/lib/api/schema";
import { first, type Search } from "@/lib/auth/search";
import { getBranches } from "@/lib/public-api";

type Schemas = components["schemas"];

export async function generateMetadata(props: LocaleParams): Promise<Metadata> {
  const t = await getTranslations({ locale: await resolveLocale(props), namespace: "Account.bookings" });
  return { title: t("title"), robots: { index: false } };
}

/** Reservations (deposit holds), test drives and saved cars. */
export default async function BookingsPage({ searchParams, ...props }: LocaleParams & { searchParams: Search }) {
  const locale = await resolveLocale(props);
  const ar = locale === "ar";
  const t = await getTranslations({ locale, namespace: "Account.bookings" });
  const pager = await getTranslations({ locale, namespace: "Account.pager" });
  const pagerLabels = { previous: pager("previous"), next: pager("next"), page: pager("page") };
  const search = await searchParams;

  // Two lists that grow, each with its own page in the URL; the wishlist is capped at 50 by the backend.
  const [reservationList, driveList, wishlist, branches] = await Promise.all([
    accountList<Schemas["Reservation"]>("sales/me/reservations/", pageFrom(search, "rpage")),
    accountList<Schemas["TestDrive"]>("sales/me/test-drives/", pageFrom(search, "dpage")),
    accountRead<Schemas["WishlistItem"][]>("sales/me/wishlist/"),
    getBranches(),
  ]);
  if (!reservationList || !driveList) return <LoadError>{t("down")}</LoadError>;
  const reservations = reservationList.rows;
  const drives = driveList.rows;

  const [f, cars, invoice] = await Promise.all([
    serverFormat(locale),
    carRefs(
      [...reservations.map((r) => r.vehicle_id), ...drives.map((d) => d.vehicle_id), ...(wishlist ?? []).map((w) => w.vehicle_id)],
      ar,
    ),
    accountInvoices<Schemas["InvoiceSummary"]>(reservations.map((r) => r.invoice_id)),
  ]);
  const branchName = new Map((branches ?? []).map((b) => [b.id, ar ? b.name_ar : b.name_en]));
  const carTitle = (id: number) => t("car", { id });
  const now = renderedAt();
  const upcoming = drives.filter((d) => new Date(d.ends_at).getTime() > now && ["requested", "confirmed"].includes(d.status ?? ""));
  const past = drives.filter((d) => !upcoming.includes(d));

  return (
    <div className="grid gap-10">
      <PageHeader
        title={t("title")}
        subtitle={t("subtitle")}
        action={
          <Link href="/showroom" className={buttonVariants({ variant: "outline", className: undefined })}>
            {t("browse")}
          </Link>
        }
      />
      <CheckoutReturn checkout={first(search.checkout, 16)} paymentId={Number(first(search.payment, 12)) || null} />

      <Section title={t("reservations")} id="reservations">
        {reservations.length ? (
          <div className="grid gap-3">
            {reservations.map((r) => {
              const bill = r.invoice_id ? invoice.get(r.invoice_id) : undefined;
              const status = r.status ?? "pending_payment";
              return (
                <ItemCard
                  key={r.id}
                  car={cars.get(r.vehicle_id)}
                  fallbackTitle={carTitle(r.vehicle_id)}
                  status={<StatusPill tone={RESERVATION_TONE[status]}>{t(`reservationStatus.${status}`)}</StatusPill>}
                  actions={
                    <>
                      {status === "pending_payment" && bill && isPayable(bill) ? (
                        <PayButton invoiceId={bill.id} returnTo="/account/bookings" label={t("payDeposit")} size="sm" />
                      ) : null}
                      {status === "pending_payment" || status === "active" ? (
                        <RecordAction action="cancelReservation" id={r.id} label={t("cancel")} confirm={t("confirmCancelReservation")} variant="ghost" />
                      ) : null}
                    </>
                  }
                >
                  <Facts
                    items={[
                      { label: t("deposit"), value: <span dir="ltr">{f.money(r.deposit, bill?.currency)}</span> },
                      { label: t("branch"), value: branchName.get(r.branch_id) ?? "—" },
                      {
                        label: status === "pending_payment" ? t("payBefore") : status === "active" ? t("heldUntil") : t("created"),
                        value: f.dateTime(status === "pending_payment" || status === "active" ? r.expires_at : r.created_at),
                      },
                    ]}
                  />
                  {status === "active" ? <p className="mt-3 text-sm">{t("activeHint")}</p> : null}
                </ItemCard>
              );
            })}
            <Pager
              pagination={reservationList.pagination}
              search={search}
              base="/account/bookings"
              param="rpage"
              hash="reservations"
              pageSize={ACCOUNT_PAGE_SIZE}
              labels={pagerLabels}
            />
          </div>
        ) : (
          <EmptyState>{t("noReservations")}</EmptyState>
        )}
      </Section>

      <Section title={t("drives")} id="drives">
        {upcoming.length ? (
          <div className="grid gap-3">
            {upcoming.map((d) => (
              <ItemCard
                key={d.id}
                car={cars.get(d.vehicle_id)}
                fallbackTitle={carTitle(d.vehicle_id)}
                status={<StatusPill tone={DRIVE_TONE[d.status ?? "requested"]}>{t(`driveStatus.${d.status ?? "requested"}`)}</StatusPill>}
                actions={<RecordAction action="cancelDrive" id={d.id} label={t("cancel")} confirm={t("confirmCancelDrive")} variant="ghost" />}
              >
                <Facts
                  items={[
                    { label: t("when"), value: f.dateTime(d.starts_at) },
                    { label: t("branch"), value: branchName.get(d.branch_id) ?? "—" },
                  ]}
                />
              </ItemCard>
            ))}
          </div>
        ) : (
          <EmptyState>{t("noDrives")}</EmptyState>
        )}
        {past.length ? (
          <details className="rounded-xl border border-border bg-surface px-4 py-3">
            <summary className="cursor-pointer text-sm font-medium">{t("pastDrives", { count: past.length })}</summary>
            <ul className="mt-3 grid gap-2 text-sm">
              {past.map((d) => (
                <li key={d.id} className="flex flex-wrap items-center justify-between gap-2">
                  <span>
                    {cars.get(d.vehicle_id)?.title || carTitle(d.vehicle_id)} · {f.dateTime(d.starts_at)}
                  </span>
                  <StatusPill tone={DRIVE_TONE[d.status ?? "completed"]}>{t(`driveStatus.${d.status ?? "completed"}`)}</StatusPill>
                </li>
              ))}
            </ul>
          </details>
        ) : null}
        <Pager
          pagination={driveList.pagination}
          search={search}
          base="/account/bookings"
          param="dpage"
          hash="drives"
          pageSize={ACCOUNT_PAGE_SIZE}
          labels={pagerLabels}
        />
      </Section>

      <Section title={t("wishlist")} id="wishlist">
        {wishlist?.length ? (
          <div className="grid gap-3">
            {wishlist.map((w) => (
              <ItemCard
                key={w.vehicle_id}
                car={cars.get(w.vehicle_id)}
                fallbackTitle={carTitle(w.vehicle_id)}
                actions={<RecordAction action="removeWish" id={w.vehicle_id} label={t("remove")} variant="ghost" />}
              >
                {cars.get(w.vehicle_id)?.listed ? null : t("gone")}
              </ItemCard>
            ))}
          </div>
        ) : (
          <EmptyState>{t("noWishlist")}</EmptyState>
        )}
      </Section>
    </div>
  );
}
