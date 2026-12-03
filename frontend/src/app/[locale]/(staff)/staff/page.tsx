import { ArrowUpRight, CircleAlert } from "lucide-react";
import type { Metadata } from "next";

import { PageHeader } from "@/components/account/bits";
import { Panel, Stat } from "@/components/staff/table";
import { Link } from "@/i18n/navigation";
import type { LocaleParams } from "@/i18n/params";
import { getMe } from "@/lib/auth/session";
import { allowed, type SectionKey } from "@/lib/staff/nav";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { type SearchParams, staffGet, staffList } from "@/lib/staff/server";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "dash.title");

interface Insights {
  since: string;
  until: string;
  sales: { leads: number; lead_conversion_percent: number; test_drives: number; deals_open: number; deals_paid: number; sales_amount: string; discounts_given: string; top_agents: { user_id: number; name?: string; full_name?: string; deals: number; amount: string }[] };
  rentals: { bookings: number; revenue: string; utilisation_percent: number; fleet_size: number; out_now: number; cancelled: number };
  money: { invoiced: string; collected: string; refunded: string; receivable: string; overdue_count: number; overdue_amount: string };
  stock: { for_sale: number; reserved: number; drafts: number; aging: number; stock_value: string; in_maintenance: number };
  buying: { requests: number; offers: number; accepted: number; bought: number; average_price: string | null };
}

/** One work-queue entry: a count read from a filtered list, shown only to roles that may open its section. */
const QUEUE: { key: string; section: SectionKey; path: string; href: string }[] = [
  { key: "leads", section: "leads", path: "sales/leads/?status=new", href: "/staff/leads?status=new" },
  { key: "drives", section: "drives", path: "sales/test-drives/?status=requested", href: "/staff/test-drives?status=requested" },
  { key: "deals", section: "deals", path: "sales/deals/?status=pending_approval", href: "/staff/deals?status=pending_approval" },
  { key: "reservations", section: "reservations", path: "sales/reservations/?status=active", href: "/staff/reservations?status=active" },
  { key: "buying", section: "buying", path: "acquisitions/requests/?status=submitted", href: "/staff/buying?status=submitted" },
  { key: "pickups", section: "bookings", path: "rentals/bookings/?status=confirmed&day={today}", href: "/staff/bookings?status=confirmed&day={today}" },
  { key: "returns", section: "bookings", path: "rentals/bookings/?status=active", href: "/staff/bookings?status=active" },
  { key: "drafts", section: "inspections", path: "catalog/vehicles/?status=draft", href: "/staff/inspections" },
  { key: "transfers", section: "transfers", path: "catalog/transfers/?status=in_transit", href: "/staff/transfers?status=in_transit" },
  { key: "overdue", section: "invoices", path: "billing/invoices/?status=overdue", href: "/staff/invoices?status=overdue" },
  { key: "payables", section: "finance", path: "billing/payables/?status=open", href: "/staff/finance" },
];

export default async function StaffHome({ searchParams, ...props }: LocaleParams & { searchParams: Promise<SearchParams> }) {
  const { t, f, session, locale } = await staffPage(props, "/staff", "dashboard");
  const search = await searchParams;
  const today = new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Damascus" });
  const queue = QUEUE.filter((item) => allowed(session.role, item.section));
  const showInsights = allowed(session.role, "invoices") || session.role === "system_admin";

  const [me, insights, counts] = await Promise.all([
    getMe(session),
    showInsights ? staffGet<Insights>("insights/dashboard/") : Promise.resolve(null),
    Promise.all(queue.map((item) => staffList(item.path.replace("{today}", today), {}, [], 1))),
  ]);
  const work = queue
    .map((item, index) => ({ ...item, href: item.href.replace("{today}", today), count: counts[index].pagination?.count ?? 0 }))
    .filter((item) => item.count > 0);
  const money = (value: string | null | undefined) => (value == null ? "—" : f.money(value));
  const s = (key: string) => t(`dash.s.${key}`);

  return (
    <div className="grid gap-8">
      <PageHeader
        title={t("dash.hello", { name: me?.user.full_name || "" })}
        subtitle={insights ? t("dash.range", { since: f.date(insights.since), until: f.date(insights.until) }) : t(`roles.${session.role}`)}
      />
      {search.denied ? (
        <p role="status" className="flex items-center gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm">
          <CircleAlert className="size-4 shrink-0" aria-hidden />
          {t("dash.denied")}
        </p>
      ) : null}

      <Panel title={t("dash.queue")}>
        {work.length ? (
          <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {work.map((item) => (
              <li key={item.key}>
                <Link
                  href={item.href}
                  className="group flex items-center justify-between gap-3 rounded-xl border border-border bg-surface-2/50 p-4 transition-colors hover:border-accent/40 hover:bg-accent/5"
                >
                  <span className="grid gap-1">
                    <span className="font-display text-3xl font-semibold tabular-nums text-accent-text">{item.count}</span>
                    <span className="text-sm text-muted-foreground">{t(`dash.q.${item.key}`)}</span>
                  </span>
                  <ArrowUpRight className="size-5 text-muted-foreground transition-transform group-hover:-translate-y-0.5 rtl:-scale-x-100" aria-hidden />
                </Link>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-muted-foreground">{t("dash.queueEmpty")}</p>
        )}
      </Panel>

      {insights ? (
        <div className="grid gap-6 xl:grid-cols-2" lang={locale}>
          <Panel title={t("dash.sales")}>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <Stat label={s("leads")} value={insights.sales.leads} hint={`${s("conversion")} ${insights.sales.lead_conversion_percent}%`} />
              <Stat label={s("drives")} value={insights.sales.test_drives} />
              <Stat label={s("dealsOpen")} value={insights.sales.deals_open} />
              <Stat label={s("dealsPaid")} value={insights.sales.deals_paid} tone="accent" />
              <Stat label={s("salesAmount")} value={money(insights.sales.sales_amount)} />
              <Stat label={s("discounts")} value={money(insights.sales.discounts_given)} />
            </div>
          </Panel>
          <Panel title={t("dash.rentals")}>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <Stat label={s("bookings")} value={insights.rentals.bookings} />
              <Stat label={s("revenue")} value={money(insights.rentals.revenue)} tone="accent" />
              <Stat label={s("utilisation")} value={`${insights.rentals.utilisation_percent}%`} />
              <Stat label={s("fleet")} value={insights.rentals.fleet_size} hint={`${s("outNow")}: ${insights.rentals.out_now}`} />
            </div>
          </Panel>
          <Panel title={t("dash.money")}>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
              <Stat label={s("invoiced")} value={money(insights.money.invoiced)} />
              <Stat label={s("collected")} value={money(insights.money.collected)} tone="accent" />
              <Stat label={s("refunded")} value={money(insights.money.refunded)} />
              <Stat label={s("receivable")} value={money(insights.money.receivable)} />
              <Stat
                label={s("overdue")}
                value={money(insights.money.overdue_amount)}
                hint={String(insights.money.overdue_count)}
                tone={insights.money.overdue_count ? "danger" : undefined}
              />
            </div>
          </Panel>
          <Panel title={t("dash.stock")}>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
              <Stat label={s("forSale")} value={insights.stock.for_sale} />
              <Stat label={s("reserved")} value={insights.stock.reserved} />
              <Stat label={s("draftsS")} value={insights.stock.drafts} />
              <Stat label={s("aging")} value={insights.stock.aging} tone={insights.stock.aging ? "danger" : undefined} />
              <Stat label={s("stockValue")} value={money(insights.stock.stock_value)} />
              <Stat label={s("maintenance")} value={insights.stock.in_maintenance} />
            </div>
          </Panel>
          <Panel title={t("dash.buying")} className="xl:col-span-2">
            <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
              <Stat label={s("requests")} value={insights.buying.requests} />
              <Stat label={s("offers")} value={insights.buying.offers} />
              <Stat label={s("accepted")} value={insights.buying.accepted} />
              <Stat label={s("bought")} value={insights.buying.bought} tone="accent" />
              <Stat label={s("avgPrice")} value={money(insights.buying.average_price)} />
            </div>
          </Panel>
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">{t("dash.noInsights")}</p>
      )}
    </div>
  );
}
