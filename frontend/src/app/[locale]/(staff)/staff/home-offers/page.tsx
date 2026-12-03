import type { Metadata } from "next";

import { LoadError, PageHeader } from "@/components/account/bits";
import { ActionButton, FormDialog } from "@/components/staff/kit";
import { CellLink, Muted, Toolbar } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import { enumChoices } from "@/lib/staff/choices";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { staffGet, staffList } from "@/lib/staff/server";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "slot.title");

interface Slot {
  position: number;
  kind: string | null;
  cta: string;
  headline_ar: string;
  headline_en: string;
  subtitle_ar: string;
  subtitle_en: string;
  badge_ar: string;
  badge_en: string;
  image: string | null;
  vehicle: { id: number; title_ar: string; title_en: string } | null;
  campaign: { id: number; name_ar: string; name_en: string } | null;
  price: { list_price: string; final_price: string; discount: string } | null;
  status: string;
  is_active: boolean;
  starts_at: string | null;
  ends_at: string | null;
  vehicle_id: number | null;
  campaign_id: number | null;
}

interface CarRow {
  id: number;
  year: number;
  stock_number: string;
  make: { name_ar: string; name_en: string };
  model: { name_ar: string; name_en: string };
}

const CTAS = ["view_car", "test_drive", "rent", "offers", "sell_car"] as const;

/** The six offer cards on the home page: which car or campaign each shows, its words, picture, dates and order. */
export default async function HomeOffersPage(props: LocaleParams) {
  const { t, f, ar, pill } = await staffPage(props, "/staff/home-offers", "slots");
  const [slots, cars, campaigns] = await Promise.all([
    staffGet<Slot[]>("storefront/manage/slots/"),
    staffList<CarRow>("catalog/vehicles/", { usage: "sale", status: "available" }, ["usage", "status"], 100),
    staffList<{ id: number; name_ar: string; name_en: string }>("promotions/campaigns/", {}, [], 100),
  ]);
  if (!slots) return <LoadError>{t("kit.loadError")}</LoadError>;
  const byPosition = new Map(slots.map((slot) => [slot.position, slot]));
  const carOptions = cars.rows.map((car) => ({ value: String(car.id), label: `${ar ? car.make.name_ar : car.make.name_en} ${ar ? car.model.name_ar : car.model.name_en} ${car.year} · ${car.stock_number}` }));
  const campaignOptions = campaigns.rows.map((c) => ({ value: String(c.id), label: ar ? c.name_ar : c.name_en }));
  const local = (value: string | null) => (value ? value.slice(0, 16) : "");

  return (
    <div className="grid gap-6">
      <PageHeader title={t("slot.title")} subtitle={t("slot.subtitle")} />
      <ol className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {[1, 2, 3, 4, 5, 6].map((position) => {
          const slot = byPosition.get(position);
          const filled = !!slot?.kind;
          const title = slot?.vehicle ? (ar ? slot.vehicle.title_ar : slot.vehicle.title_en) : slot?.campaign ? (ar ? slot.campaign.name_ar : slot.campaign.name_en) : null;
          const base = `/api/v1/storefront/manage/slots/${position}`;
          return (
            <li key={position} className="grid content-start gap-3 overflow-hidden rounded-2xl border border-border bg-surface shadow-sm">
              <div className="relative aspect-[16/9] bg-surface-2">
                {slot?.image ? (
                  // eslint-disable-next-line @next/next/no-img-element -- backend media
                  <img src={slot.image} alt={title ?? ""} className="absolute inset-0 size-full object-cover" loading="lazy" />
                ) : (
                  <span className="absolute inset-0 grid place-items-center text-sm text-muted-foreground">{t("slot.noImage")}</span>
                )}
                <span className="absolute start-3 top-3 grid size-8 place-items-center rounded-full bg-background/90 font-display font-semibold">{position}</span>
                {(ar ? slot?.badge_ar : slot?.badge_en) ? (
                  <span className="absolute end-3 top-3 rounded-full bg-accent px-3 py-1 text-xs font-semibold text-on-accent">{ar ? slot?.badge_ar : slot?.badge_en}</span>
                ) : null}
              </div>
              <div className="grid gap-2 px-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="font-display font-semibold">{(ar ? slot?.headline_ar : slot?.headline_en) || title || t("slot.empty")}</h2>
                  {pill("slot", filled ? slot!.status : "empty")}
                </div>
                {(ar ? slot?.subtitle_ar : slot?.subtitle_en) ? <p className="text-sm text-muted-foreground">{ar ? slot?.subtitle_ar : slot?.subtitle_en}</p> : null}
                {slot?.vehicle ? <CellLink href={`/staff/cars/${slot.vehicle.id}`}>{title}</CellLink> : null}
                {slot?.price ? (
                  <Muted>
                    {f.money(slot.price.final_price)}
                    {Number(slot.price.discount) > 0 ? ` · ${t("slot.was", { amount: f.money(slot.price.list_price) })}` : ""}
                  </Muted>
                ) : null}
                {slot?.starts_at || slot?.ends_at ? (
                  <Muted>
                    {slot.starts_at ? f.dateTime(slot.starts_at) : "…"} → {slot.ends_at ? f.dateTime(slot.ends_at) : "…"}
                  </Muted>
                ) : null}
              </div>
              <div className="px-4 pb-4">
                <Toolbar>
                  <FormDialog
                    trigger={filled ? t("slot.edit") : t("slot.fill")}
                    title={t("slot.editN", { n: position })}
                    description={t("slot.editHelp")}
                    method="PUT"
                    path={`${base}/`}
                    wide
                    transform="specs"
                    variant={filled ? "outline" : "accent"}
                    fields={[
                      { name: "kind", label: t("kit.kind"), kind: "select", required: true, options: enumChoices(t, "slotKind", ["vehicle", "campaign"]), value: slot?.kind ?? "vehicle" },
                      { name: "vehicle_id", label: t("kit.car"), kind: "select", integer: true, options: carOptions, value: slot?.vehicle_id ? String(slot.vehicle_id) : "", help: t("slot.carHelp") },
                      { name: "campaign_id", label: t("slot.campaign"), kind: "select", integer: true, options: campaignOptions, value: slot?.campaign_id ? String(slot.campaign_id) : "", help: t("slot.campaignHelp") },
                      { name: "cta", label: t("slot.cta"), kind: "select", required: true, options: enumChoices(t, "cta", CTAS), value: slot?.cta ?? "view_car" },
                      { name: "headline_ar", label: t("slot.headlineAr"), kind: "text", value: slot?.headline_ar ?? "" },
                      { name: "headline_en", label: t("slot.headlineEn"), kind: "text", value: slot?.headline_en ?? "" },
                      { name: "subtitle_ar", label: t("slot.subtitleAr"), kind: "text", value: slot?.subtitle_ar ?? "" },
                      { name: "subtitle_en", label: t("slot.subtitleEn"), kind: "text", value: slot?.subtitle_en ?? "" },
                      { name: "badge_ar", label: t("slot.badgeAr"), kind: "text", value: slot?.badge_ar ?? "" },
                      { name: "badge_en", label: t("slot.badgeEn"), kind: "text", value: slot?.badge_en ?? "" },
                      { name: "starts_at", label: t("kit.from"), kind: "datetime", value: local(slot?.starts_at ?? null) },
                      { name: "ends_at", label: t("kit.to"), kind: "datetime", value: local(slot?.ends_at ?? null) },
                      { name: "is_active", label: t("slot.visible"), kind: "checkbox", value: slot?.is_active ?? true, help: t("slot.visible") },
                    ]}
                    submit={t("kit.save")}
                  />
                  {filled ? (
                    <>
                      <FormDialog
                        trigger={t("slot.image")}
                        title={t("slot.image")}
                        description={t("slot.imageHelp")}
                        method="PUT"
                        path={`${base}/image/`}
                        multipart
                        fields={[{ name: "image", label: t("car.photo"), kind: "file", required: true }]}
                        submit={t("car.upload")}
                        variant="ghost"
                      />
                      <ActionButton method="PATCH" path={`${base}/active/`} body={{ is_active: !slot!.is_active }} label={slot!.is_active ? t("slot.hide") : t("slot.show")} variant="ghost" />
                      <ActionButton method="DELETE" path={`${base}/`} label={t("slot.clear")} confirm={t("kit.areYouSure")} variant="ghost" />
                    </>
                  ) : null}
                  {position > 1 ? <ActionButton path="/api/v1/storefront/manage/slots/swap/" body={{ first: position - 1, second: position }} label={t("slot.earlier")} variant="ghost" /> : null}
                </Toolbar>
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
