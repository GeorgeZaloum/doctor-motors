import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { EmptyState, Facts, ItemCard, LoadError, PageHeader, Section, StatusPill } from "@/components/account/bits";
import { RecordAction } from "@/components/account/record-action";
import { buttonVariants } from "@/components/ui/button";
import { Link } from "@/i18n/navigation";
import { type LocaleParams, resolveLocale } from "@/i18n/params";
import { serverFormat } from "@/lib/account/format";
import { ACCOUNT_PAGE_SIZE, accountList, accountRead, renderedAt } from "@/lib/account/server";
import { Pager, pageFrom } from "@/components/ui/pager";
import type { Search } from "@/lib/auth/search";
import { SELL_TONE } from "@/lib/account/status";
import type { components } from "@/lib/api/schema";
import { getBranches, getMakes, getModels } from "@/lib/public-api";

type Schemas = components["schemas"];

export async function generateMetadata(props: LocaleParams): Promise<Metadata> {
  const t = await getTranslations({ locale: await resolveLocale(props), namespace: "Account.sell" });
  return { title: t("title"), robots: { index: false } };
}

/** Cars the customer offered us (sell or trade-in): status, estimate, appointment, offers to answer. */
export default async function SellRequestsPage({ searchParams, ...props }: LocaleParams & { searchParams: Search }) {
  const locale = await resolveLocale(props);
  const ar = locale === "ar";
  const t = await getTranslations({ locale, namespace: "Account.sell" });
  const pager = await getTranslations({ locale, namespace: "Account.pager" });
  const search = await searchParams;

  const [list, credits, makes, branches] = await Promise.all([
    accountList<Schemas["SellRequest"]>("acquisitions/me/requests/", pageFrom(search)),
    accountRead<Schemas["Credit"][]>("acquisitions/me/trade-in-credits/"),
    getMakes(),
    getBranches(),
  ]);
  if (!list) return <LoadError>{t("down")}</LoadError>;
  const requests = list.rows;
  const f = await serverFormat(locale);
  const now = renderedAt();
  const makeName = new Map((makes ?? []).map((m) => [m.id, ar ? m.name_ar : m.name_en]));
  const modelLists = await Promise.all([...new Set(requests.map((r) => r.make_id))].map((id) => getModels(id)));
  const modelName = new Map(modelLists.flatMap((list) => list ?? []).map((m) => [m.id, ar ? m.name_ar : m.name_en]));
  const branchName = new Map((branches ?? []).map((b) => [b.id, ar ? b.name_ar : b.name_en]));
  const open = ["submitted", "appointment", "appraised", "offered"];

  return (
    <div className="grid gap-10">
      <PageHeader
        title={t("title")}
        subtitle={t("subtitle")}
        action={
          <Link href="/sell/request" className={buttonVariants({ variant: "outline", className: undefined })}>
            {t("new")}
          </Link>
        }
      />
      {requests.length ? (
        <div className="grid gap-4">
          {requests.map((r) => {
            const status = r.status ?? "submitted";
            const offer = r.offers.find((o) => o.status === "open" && new Date(o.expires_at).getTime() > now);
            const title = `${makeName.get(r.make_id) ?? ""} ${modelName.get(r.model_id) ?? ""} ${r.year}`.trim();
            return (
              <ItemCard
                key={r.id}
                car={r.photos[0] ? { id: 0, title, year: null, cover: r.photos[0], listed: false } : undefined}
                fallbackTitle={title}
                status={<StatusPill tone={SELL_TONE[status]}>{t(`statuses.${status}`)}</StatusPill>}
                actions={
                  <>
                    {offer ? (
                      <>
                        <RecordAction action="acceptOffer" id={r.id} label={t("accept")} confirm={t("confirmAccept", { amount: f.money(offer.amount) })} variant="accent" />
                        <RecordAction action="rejectOffer" id={r.id} label={t("reject")} confirm={t("confirmReject")} variant="ghost" />
                      </>
                    ) : null}
                    {open.includes(status) && !offer ? (
                      <RecordAction action="cancelSellRequest" id={r.id} label={t("cancel")} confirm={t("confirmCancel")} variant="ghost" />
                    ) : null}
                  </>
                }
              >
                <Facts
                  items={[
                    { label: t("purpose"), value: t(`purposes.${r.purpose}`) },
                    { label: t("mileage"), value: `${f.number(r.mileage_km)} km` },
                    { label: t("branch"), value: branchName.get(r.branch_id) ?? "—" },
                    ...(r.estimate_low && r.estimate_high
                      ? [{ label: t("estimate"), value: <span dir="ltr">{`${f.money(r.estimate_low)} – ${f.money(r.estimate_high)}`}</span> }]
                      : []),
                    ...(r.appointment_at ? [{ label: t("appointment"), value: f.dateTime(r.appointment_at) }] : []),
                  ]}
                />
                {offer ? (
                  <div className="mt-4 grid gap-1 rounded-xl border border-accent/30 bg-accent/8 p-4 text-foreground">
                    <p className="text-sm text-muted-foreground">{t("offerTitle")}</p>
                    <p className="font-display text-2xl font-semibold" dir="ltr">
                      {f.money(offer.amount)}
                    </p>
                    <p className="text-sm">{t("offerExpires", { when: f.dateTime(offer.expires_at) })}</p>
                  </div>
                ) : null}
                {status === "submitted" ? <p className="mt-3 text-sm">{t("submittedHint")}</p> : null}
                {status === "accepted" ? <p className="mt-3 text-sm">{t("acceptedHint")}</p> : null}
              </ItemCard>
            );
          })}
          <Pager
            pagination={list.pagination}
            search={search}
            base="/account/sell"
            pageSize={ACCOUNT_PAGE_SIZE}
            labels={{ previous: pager("previous"), next: pager("next"), page: pager("page") }}
          />
        </div>
      ) : (
        <EmptyState
          action={
            <Link href="/sell" className={buttonVariants({ variant: "accent", className: undefined })}>
              {t("start")}
            </Link>
          }
        >
          {t("empty")}
        </EmptyState>
      )}

      {credits?.length ? (
        <Section title={t("credits")} id="credits">
          <ul className="grid gap-2">
            {credits.map((c) => (
              <li key={c.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 rounded-xl border border-border bg-surface px-4 py-3 text-sm">
                <span className="font-display text-lg font-semibold" dir="ltr">
                  {f.money(c.amount)}
                </span>
                <span className="text-muted-foreground">{t("creditUntil", { when: f.date(c.expires_at) })}</span>
                <span className="ms-auto">
                  <StatusPill tone={c.status === "available" ? "success" : "neutral"}>{t(`creditStatus.${c.status ?? "available"}`)}</StatusPill>
                </span>
              </li>
            ))}
          </ul>
        </Section>
      ) : null}
    </div>
  );
}
