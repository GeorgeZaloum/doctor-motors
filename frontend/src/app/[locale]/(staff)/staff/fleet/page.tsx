import type { Metadata } from "next";

import { LoadError, PageHeader } from "@/components/account/bits";
import { FormDialog } from "@/components/staff/kit";
import { CellLink, DataTable, Muted, Panel } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import { enumChoices } from "@/lib/staff/choices";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { branchNames, staffGet, staffList } from "@/lib/staff/server";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "fleet.title");

interface FleetCar {
  vehicle_id: number;
  title_ar: string;
  title_en: string;
  branch_id: number;
  daily: string;
  weekly_daily: string;
  monthly_daily: string;
  deposit: string;
  km_per_day: number;
  driving: {
    unlimited_km: boolean;
    extra_km_fee: string;
    fuel_policy: string;
    energy: string | null;
    tank_capacity: string | null;
    fee_per_eighth: string | null;
    prepaid_price: string | null;
  };
}

interface FuelPrice {
  energy: string;
  price: string;
  updated_at: string;
}

interface RentalVehicle {
  id: number;
  stock_number: string;
  year: number;
  status: string;
  branch_id: number;
  make: { name_ar: string; name_en: string };
  model: { name_ar: string; name_en: string };
}

interface Extra {
  code: string;
  name_ar: string;
  name_en: string;
  kind: string;
  price: string;
  is_insurance: boolean;
  max_quantity: number;
}

interface Season {
  id: number;
  name_ar: string;
  name_en: string;
  starts_on: string;
  ends_on: string;
  percent: string;
}

/** The rental fleet's prices (per car), the add-ons customers can pick, and seasonal price changes. */
export default async function FleetPage(props: LocaleParams) {
  const { t, f, ar, pill, word } = await staffPage(props, "/staff/fleet", "fleet");
  const [fleet, cars, extras, seasons, branches, fuel] = await Promise.all([
    staffGet<FleetCar[]>("rentals/fleet/"),
    staffList<RentalVehicle>("catalog/vehicles/", { usage: "rental" }, ["usage"], 100),
    staffGet<Extra[]>("rentals/extras/"),
    staffGet<Season[]>("rentals/manage/seasons/"),
    branchNames(ar),
    staffGet<FuelPrice[]>("rentals/manage/fuel-prices/"),
  ]);
  const rates = new Map((fleet ?? []).map((row) => [row.vehicle_id, row]));
  const rateFields = (rate?: FleetCar) => [
    { name: "daily", label: t("fleet.daily"), kind: "money" as const, required: true, value: rate?.daily ?? "" },
    { name: "weekly_daily", label: t("fleet.weekly"), kind: "money" as const, required: true, value: rate?.weekly_daily ?? "" },
    { name: "monthly_daily", label: t("fleet.monthly"), kind: "money" as const, required: true, value: rate?.monthly_daily ?? "" },
    { name: "deposit", label: t("fleet.deposit"), kind: "money" as const, required: true, value: rate?.deposit ?? "300" },
    { name: "km_per_day", label: t("fleet.km"), kind: "number" as const, value: String(rate?.km_per_day ?? 250) },
    { name: "extra_km_fee", label: t("fleet.extraKm"), kind: "money" as const, value: rate?.driving.extra_km_fee ?? "0.15" },
    { name: "unlimited_km", label: t("fleet.unlimited"), kind: "checkbox" as const, value: rate?.driving.unlimited_km ?? false, help: t("fleet.unlimited") },
    {
      name: "fuel_policy",
      label: t("fleet.fuelPolicy"),
      kind: "select" as const,
      required: true,
      options: [
        { value: "full_to_full", label: t("fleet.fullToFull") },
        { value: "prepaid", label: t("fleet.prepaid") },
      ],
      value: rate?.driving.fuel_policy ?? "full_to_full",
    },
    { name: "tank_capacity", label: t("fleet.tank"), kind: "money" as const, value: rate?.driving.tank_capacity ?? "", help: t("fleet.tankHelp") },
    { name: "late_hour_fee", label: t("fleet.lateHour"), kind: "money" as const, value: "10" },
    { name: "min_days", label: t("fleet.minDays"), kind: "number" as const, value: "1" },
    { name: "is_bookable", label: t("fleet.bookable"), kind: "checkbox" as const, value: true, help: t("fleet.bookable") },
  ];

  return (
    <div className="grid gap-6">
      <PageHeader title={t("fleet.title")} subtitle={t("fleet.subtitle")} />
      {!cars.ok ? (
        <LoadError>{t("kit.loadError")}</LoadError>
      ) : (
        <DataTable
          caption={t("fleet.title")}
          rows={cars.rows}
          rowKey={(row) => row.id}
          empty={t("fleet.empty")}
          columns={[
            {
              header: t("kit.car"),
              cell: (row) => (
                <>
                  <CellLink href={`/staff/cars/${row.id}`}>{`${ar ? row.make.name_ar : row.make.name_en} ${ar ? row.model.name_ar : row.model.name_en} ${row.year}`}</CellLink>
                  <Muted>{row.stock_number}</Muted>
                </>
              ),
            },
            { header: t("kit.branch"), cell: (row) => branches.get(row.branch_id) ?? "—", hideSm: true },
            { header: t("kit.status"), cell: (row) => pill("vehicle", row.status) },
            {
              header: t("fleet.daily"),
              cell: (row) => {
                const rate = rates.get(row.id);
                return rate ? (
                  <>
                    <span className="font-medium">{f.money(rate.daily)}</span>
                    <Muted>
                      {t("fleet.weekly")} {f.money(rate.weekly_daily)} · {t("fleet.monthly")} {f.money(rate.monthly_daily)}
                    </Muted>
                  </>
                ) : (
                  <Muted>{t("fleet.noRate")}</Muted>
                );
              },
            },
            { header: t("fleet.deposit"), cell: (row) => (rates.get(row.id) ? f.money(rates.get(row.id)!.deposit) : "—"), hideSm: true },
            {
              header: t("fleet.terms"),
              cell: (row) => {
                const d = rates.get(row.id)?.driving;
                if (!d) return "—";
                return (
                  <>
                    <span className="block text-sm">{d.unlimited_km ? t("fleet.unlimited") : `${rates.get(row.id)!.km_per_day} km · ${f.money(d.extra_km_fee)}/km`}</span>
                    <Muted>
                      {d.fuel_policy === "prepaid" ? t("fleet.prepaid") : t("fleet.fullToFull")}
                      {d.tank_capacity ? ` · ${Number(d.tank_capacity)} ${d.energy === "electricity" ? "kWh" : "L"}` : ` · ${t("fleet.noTank")}`}
                    </Muted>
                  </>
                );
              },
              hideSm: true,
            },
            {
              header: t("kit.actions"),
              cell: (row) => (
                <FormDialog
                  trigger={rates.get(row.id) ? t("fleet.editRate") : t("fleet.setRate")}
                  title={t("fleet.editRate")}
                  description={t("fleet.rateHelp")}
                  method="PUT"
                  path={`/api/v1/rentals/manage/rates/${row.id}/`}
                  fields={rateFields(rates.get(row.id))}
                  submit={t("kit.save")}
                  variant={rates.get(row.id) ? "ghost" : "accent"}
                />
              ),
            },
          ]}
        />
      )}

      <Panel title={t("fleet.fuelPrices")}>
        <p className="text-sm text-muted-foreground">{t("fleet.fuelPricesHelp")}</p>
        <DataTable
          caption={t("fleet.fuelPrices")}
          rows={fuel ?? []}
          rowKey={(row) => row.energy}
          empty={t("kit.empty")}
          columns={[
            { header: t("fleet.energy"), cell: (row) => word("energy", row.energy) },
            { header: t("kit.price"), cell: (row) => <span dir="ltr">${Number(row.price).toFixed(3)} / {row.energy === "electricity" ? "kWh" : "L"}</span> },
            { header: t("buy.updated"), cell: (row) => f.date(row.updated_at), hideSm: true },
            {
              header: t("kit.actions"),
              cell: (row) => (
                <FormDialog
                  trigger={t("fleet.editRate")}
                  title={`${t("fleet.fuelPrices")} — ${word("energy", row.energy)}`}
                  method="PUT"
                  path={`/api/v1/rentals/manage/fuel-prices/${row.energy}/`}
                  fields={[{ name: "price", label: t("kit.price"), kind: "money", required: true, value: row.price }]}
                  submit={t("kit.save")}
                  variant="ghost"
                />
              ),
            },
          ]}
        />
      </Panel>

      <div className="grid gap-6 xl:grid-cols-2">
        <Panel
          title={t("fleet.extras")}
          action={
            <FormDialog
              trigger={t("fleet.addExtra")}
              title={t("fleet.addExtra")}
              path="/api/v1/rentals/manage/extras/"
              fields={[
                { name: "code", label: t("fleet.code"), kind: "text", required: true, help: t("fleet.codeHelp") },
                { name: "kind", label: t("kit.kind"), kind: "select", required: true, options: enumChoices(t, "extraKind", ["per_day", "per_booking"]) },
                { name: "name_ar", label: t("fleet.nameAr"), kind: "text", required: true },
                { name: "name_en", label: t("fleet.nameEn"), kind: "text", required: true },
                { name: "price", label: t("kit.price"), kind: "money", required: true },
                { name: "max_quantity", label: t("fleet.maxQty"), kind: "number", value: "1" },
                { name: "is_insurance", label: t("fleet.insurance"), kind: "checkbox", help: t("fleet.insurance") },
              ]}
              submit={t("kit.save")}
            />
          }
        >
          <DataTable
            caption={t("fleet.extras")}
            rows={extras ?? []}
            rowKey={(row) => row.code}
            empty={t("kit.empty")}
            columns={[
              {
                header: t("kit.name"),
                cell: (row) => (
                  <>
                    {ar ? row.name_ar : row.name_en}
                    <Muted>{row.code}</Muted>
                  </>
                ),
              },
              { header: t("kit.kind"), cell: (row) => word("extraKind", row.kind) },
              { header: t("kit.price"), cell: (row) => f.money(row.price) },
              { header: t("fleet.insurance"), cell: (row) => (row.is_insurance ? t("kit.yes") : t("kit.no")) },
            ]}
          />
        </Panel>

        <Panel
          title={t("fleet.seasons")}
          action={
            <FormDialog
              trigger={t("fleet.addSeason")}
              title={t("fleet.addSeason")}
              description={t("fleet.seasonHelp")}
              path="/api/v1/rentals/manage/seasons/"
              fields={[
                { name: "name_ar", label: t("fleet.nameAr"), kind: "text", required: true },
                { name: "name_en", label: t("fleet.nameEn"), kind: "text", required: true },
                { name: "starts_on", label: t("kit.from"), kind: "date", required: true },
                { name: "ends_on", label: t("kit.to"), kind: "date", required: true },
                { name: "percent", label: t("fleet.percent"), kind: "money", required: true, help: t("fleet.percentHelp") },
              ]}
              submit={t("kit.save")}
            />
          }
        >
          <DataTable
            caption={t("fleet.seasons")}
            rows={seasons ?? []}
            rowKey={(row) => row.id}
            empty={t("fleet.noSeasons")}
            columns={[
              { header: t("kit.name"), cell: (row) => (ar ? row.name_ar : row.name_en) },
              { header: t("kit.from"), cell: (row) => f.date(row.starts_on) },
              { header: t("kit.to"), cell: (row) => f.date(row.ends_on) },
              { header: t("fleet.percent"), cell: (row) => <span dir="ltr">{Number(row.percent) > 0 ? "+" : ""}{row.percent}%</span> },
            ]}
          />
        </Panel>
      </div>
    </div>
  );
}
