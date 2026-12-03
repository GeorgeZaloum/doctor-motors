import type { Metadata } from "next";

import { LoadError, PageHeader } from "@/components/account/bits";
import { ActionButton, FormDialog } from "@/components/staff/kit";
import { Details, Muted, Panel, Toolbar } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import type { FieldSpec } from "@/lib/staff/form";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { staffGet, staffList } from "@/lib/staff/server";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "branch.title");

interface Branch {
  id: number;
  code: string;
  name_ar: string;
  name_en: string;
  city_ar: string;
  city_en: string;
  address_ar: string;
  address_en: string;
  phone: string;
  email: string;
  latitude: string | null;
  longitude: string | null;
  offers_sales: boolean;
  offers_rentals: boolean;
  is_active: boolean;
  hours: { weekday: number; opens: string; closes: string }[];
}

interface Holiday {
  id: number;
  date: string;
  name_ar: string;
  name_en: string;
}

const DAYS = [5, 6, 0, 1, 2, 3, 4] as const; // Saturday first, as the week reads here

/** The company's branches: details, services, opening hours and holidays (system admin). */
export default async function BranchesPage(props: LocaleParams) {
  const { t, f, ar, word } = await staffPage(props, "/staff/branches", "branches");
  const list = await staffList<Branch>("branches/manage/", {}, [], 100);
  const holidays = await Promise.all(list.rows.map((b) => staffGet<Holiday[]>(`branches/${b.id}/holidays/`)));

  const branchFields = (b?: Branch): FieldSpec[] => [
    ...(b ? [] : [{ name: "code", label: t("fleet.code"), kind: "text" as const, required: true, help: t("branch.codeHelp") }]),
    { name: "name_ar", label: t("fleet.nameAr"), kind: "text", required: true, value: b?.name_ar ?? "" },
    { name: "name_en", label: t("fleet.nameEn"), kind: "text", required: true, value: b?.name_en ?? "" },
    { name: "city_ar", label: t("branch.cityAr"), kind: "text", required: true, value: b?.city_ar ?? "" },
    { name: "city_en", label: t("branch.cityEn"), kind: "text", required: true, value: b?.city_en ?? "" },
    { name: "address_ar", label: t("branch.addressAr"), kind: "text", required: true, value: b?.address_ar ?? "", wide: true },
    { name: "address_en", label: t("branch.addressEn"), kind: "text", required: true, value: b?.address_en ?? "", wide: true },
    { name: "phone", label: t("kit.phone"), kind: "tel", value: b?.phone ?? "" },
    { name: "email", label: t("kit.email"), kind: "email", value: b?.email ?? "" },
    { name: "latitude", label: t("branch.lat"), kind: "text", value: b?.latitude ?? "" },
    { name: "longitude", label: t("branch.lng"), kind: "text", value: b?.longitude ?? "" },
    { name: "offers_sales", label: t("branch.sales"), kind: "checkbox", value: b?.offers_sales ?? true, help: t("branch.sales") },
    { name: "offers_rentals", label: t("branch.rentals"), kind: "checkbox", value: b?.offers_rentals ?? true, help: t("branch.rentals") },
    { name: "is_active", label: t("branch.active"), kind: "checkbox", value: b?.is_active ?? true, help: t("branch.active") },
  ];

  const hourFields = (b: Branch): FieldSpec[] =>
    DAYS.flatMap((day) => {
      const row = b.hours.find((h) => h.weekday === day);
      const label = word("weekday", String(day));
      return [
        { name: `open_${day}`, label: `${label} · ${t("branch.opens")}`, kind: "time" as const, value: row?.opens.slice(0, 5) ?? "" },
        { name: `close_${day}`, label: `${label} · ${t("branch.closes")}`, kind: "time" as const, value: row?.closes.slice(0, 5) ?? "" },
      ];
    });

  return (
    <div className="grid gap-6">
      <PageHeader
        title={t("branch.title")}
        subtitle={t("branch.subtitle")}
        action={<FormDialog trigger={t("branch.add")} title={t("branch.add")} path="/api/v1/branches/manage/" fields={branchFields()} submit={t("kit.create")} variant="accent" wide transform="specs" />}
      />
      {!list.ok ? (
        <LoadError>{t("kit.loadError")}</LoadError>
      ) : (
        <div className="grid gap-6 xl:grid-cols-2">
          {list.rows.map((b, index) => (
            <Panel
              key={b.id}
              title={
                <span className="flex flex-wrap items-center gap-2">
                  {ar ? b.name_ar : b.name_en}
                  <Muted>{ar ? b.city_ar : b.city_en}</Muted>
                </span>
              }
              action={
                <Toolbar>
                  <FormDialog trigger={t("branch.edit")} title={t("branch.edit")} method="PATCH" path={`/api/v1/branches/manage/${b.id}/`} fields={branchFields(b)} submit={t("kit.save")} variant="ghost" wide />
                  <FormDialog trigger={t("branch.hours")} title={t("branch.hours")} description={t("branch.hoursHelp")} method="PUT" path={`/api/v1/branches/manage/${b.id}/hours/`} fields={hourFields(b)} submit={t("kit.save")} variant="ghost" transform="hours" />
                  <FormDialog
                    trigger={t("branch.addHoliday")}
                    title={t("branch.addHoliday")}
                    path="/api/v1/branches/manage/holidays/"
                    fixed={{ branch_id: b.id }}
                    fields={[
                      { name: "date", label: t("kit.date"), kind: "date", required: true },
                      { name: "name_ar", label: t("fleet.nameAr"), kind: "text", required: true },
                      { name: "name_en", label: t("fleet.nameEn"), kind: "text", required: true },
                    ]}
                    submit={t("kit.save")}
                    variant="ghost"
                  />
                </Toolbar>
              }
            >
              <Details
                items={[
                  { label: t("fleet.code"), value: <span dir="ltr">{b.code}</span> },
                  { label: t("branch.address"), value: ar ? b.address_ar : b.address_en },
                  { label: t("kit.phone"), value: <span dir="ltr">{b.phone || "—"}</span> },
                  { label: t("kit.email"), value: <span dir="ltr">{b.email || "—"}</span> },
                  {
                    label: t("branch.services"),
                    value: [b.offers_sales ? t("branch.sales") : null, b.offers_rentals ? t("branch.rentals") : null].filter(Boolean).join(" · ") || "—",
                  },
                  { label: t("branch.active"), value: b.is_active ? t("kit.yes") : t("kit.no") },
                ]}
              />
              <div className="grid gap-1 text-sm">
                <span className="text-xs text-muted-foreground">{t("branch.hours")}</span>
                <ul className="grid grid-cols-2 gap-x-6 gap-y-1 sm:grid-cols-3">
                  {DAYS.map((day) => {
                    const row = b.hours.find((h) => h.weekday === day);
                    return (
                      <li key={day} className="flex justify-between gap-2">
                        <span>{word("weekday", String(day))}</span>
                        <span dir="ltr" className={row ? "tabular-nums" : "text-muted-foreground"}>
                          {row ? `${row.opens.slice(0, 5)}–${row.closes.slice(0, 5)}` : t("branch.closed")}
                        </span>
                      </li>
                    );
                  })}
                </ul>
              </div>
              <div className="grid gap-1 text-sm">
                <span className="text-xs text-muted-foreground">{t("branch.holidays")}</span>
                {holidays[index]?.length ? (
                  <ul className="grid gap-1">
                    {holidays[index]!.map((h) => (
                      <li key={h.id} className="flex flex-wrap items-center justify-between gap-2">
                        <span>
                          {f.date(h.date)} · {ar ? h.name_ar : h.name_en}
                        </span>
                        <ActionButton method="DELETE" path={`/api/v1/branches/manage/holidays/${h.id}/`} label={t("branch.remove")} confirm={t("kit.areYouSure")} variant="ghost" />
                      </li>
                    ))}
                  </ul>
                ) : (
                  <Muted>{t("branch.noHolidays")}</Muted>
                )}
              </div>
            </Panel>
          ))}
        </div>
      )}
    </div>
  );
}
