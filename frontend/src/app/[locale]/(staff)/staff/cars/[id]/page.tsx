import { CarFront, ExternalLink } from "lucide-react";
import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { LoadError, PageHeader } from "@/components/account/bits";
import { ActionButton, FormDialog } from "@/components/staff/kit";
import { BackLink, CellLink, DataTable, Details, Panel, Toolbar } from "@/components/staff/table";
import { buttonVariants } from "@/components/ui/button";
import type { LocaleParams } from "@/i18n/params";
import { branchChoices, featureList, statusChoices } from "@/lib/staff/choices";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { branchNames, staffGet, staffGetOr404 } from "@/lib/staff/server";
import { featureCodes, type VehicleRecord, vehicleFields } from "@/lib/staff/vehicle-form";
import { makeModelChoices, vocab } from "@/lib/staff/vocab";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "car.title");

type Params = { params: Promise<{ locale: string; id: string }> };

interface History {
  statuses: { from_status: string; to_status: string; at: string; by_user_id: number | null; reason: string }[];
  prices: { old_price: string | null; new_price: string | null; at: string; by_user_id: number | null }[];
}

interface Inspection {
  id: number;
  status: string;
  odometer_km: number;
  score: number | null;
  grade: string | null;
  certified: boolean;
  verify_code: string;
  completed_at: string | null;
  created_at: string;
}

/** One car: every spec, photos, status moves, price history, Doctor Check reports, transfer to another branch. */
export default async function CarPage(props: Params) {
  const { id: raw } = await props.params;
  const id = Number(raw);
  if (!Number.isInteger(id) || id <= 0) notFound();
  const { t, f, ar, pill, may, word } = await staffPage(props, `/staff/cars/${id}`, "cars");
  const car = await staffGetOr404<VehicleRecord>(`catalog/vehicles/${id}/`);
  if (!car) return <LoadError>{t("kit.loadError")}</LoadError>;

  const manage = may("manageFleet");
  const [history, inspections, branches, words, features, branchOptions] = await Promise.all([
    staffGet<History>(`catalog/vehicles/${id}/history/`),
    staffGet<Inspection[]>(`catalog/vehicles/${id}/inspections/`),
    branchNames(ar),
    vocab(ar),
    featureList(),
    branchChoices(ar),
  ]);
  const editFields = manage
    ? vehicleFields({
        t,
        vocab: words,
        makes: [],
        models: (await makeModelChoices(ar)).models,
        branches: [],
        features: features.map((x) => ({ value: x.code, label: ar ? x.name_ar : x.name_en })),
        car,
      })
    : [];
  const title = `${ar ? car.make.name_ar : car.make.name_en} ${ar ? car.model.name_ar : car.model.name_en} ${car.year}`;
  const featureName = new Map(features.map((x) => [x.code, ar ? x.name_ar : x.name_en]));
  const listed = ["available", "reserved"].includes(car.status) && car.usage === "sale";
  const openInspection = inspections?.find((i) => i.status === "in_progress");

  return (
    <div className="grid gap-6">
      <BackLink href="/staff/cars">{t("car.title")}</BackLink>
      <PageHeader
        title={
          <span className="flex flex-wrap items-center gap-3">
            {title} {pill("vehicle", car.status)}
          </span>
        }
        subtitle={`${car.stock_number} · ${word("usage", car.usage)} · ${branches.get(car.branch_id) ?? ""}`}
        action={
          <Toolbar>
            {listed ? (
              <a href={`/${ar ? "ar" : "en"}/showroom/${car.id}`} target="_blank" rel="noreferrer" className={buttonVariants({ variant: "ghost", size: "sm" })}>
                <ExternalLink aria-hidden /> {t("car.public")}
              </a>
            ) : null}
            {manage ? (
              <>
                <FormDialog
                  trigger={t("car.edit")}
                  title={t("car.edit")}
                  method="PATCH"
                  path={`/api/v1/catalog/vehicles/${car.id}/`}
                  fields={editFields}
                  submit={t("kit.saveChanges")}
                  wide
                />
                <FormDialog
                  trigger={t("car.move")}
                  title={t("car.move")}
                  description={t("car.moveHelp")}
                  path={`/api/v1/catalog/vehicles/${car.id}/move/`}
                  fields={[
                    { name: "to_status", label: t("car.toStatus"), kind: "select", required: true, options: statusChoices(t, "vehicle", ["draft", "available", "maintenance", "retired"]) },
                    { name: "reason", label: t("kit.reason"), kind: "textarea" },
                  ]}
                  submit={t("kit.save")}
                />
                <FormDialog
                  trigger={t("car.transfer")}
                  title={t("car.transfer")}
                  description={t("car.transferHelp")}
                  path="/api/v1/catalog/transfers/"
                  fixed={{ vehicle_id: car.id }}
                  fields={[
                    { name: "to_branch_id", label: t("kit.to"), kind: "select", required: true, integer: true, options: branchOptions.filter((b) => b.value !== String(car.branch_id)) },
                    { name: "note", label: t("kit.notes"), kind: "textarea" },
                  ]}
                  submit={t("car.transfer")}
                />
              </>
            ) : null}
            {may("inspect") && !openInspection ? (
              <FormDialog
                trigger={t("insp.start")}
                title={t("insp.start")}
                description={t("insp.startHelp")}
                path={`/api/v1/catalog/vehicles/${car.id}/inspections/`}
                fields={[{ name: "odometer_km", label: t("car.f.mileage"), kind: "number", required: true, value: String(car.mileage_km) }]}
                submit={t("insp.start")}
                variant="accent"
                go="/staff/inspections/{id}"
              />
            ) : null}
          </Toolbar>
        }
      />

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_24rem]">
        <div className="grid content-start gap-6">
          <Panel title={t("car.specs")}>
            <Details
              items={[
                { label: t("car.f.vin"), value: <span dir="ltr">{car.vin}</span> },
                { label: t("car.f.plate"), value: car.plate_number || "—" },
                { label: t("car.f.trim"), value: car.trim || "—" },
                { label: t("car.f.body"), value: words.label("body_types", car.body_type) },
                { label: t("car.f.condition"), value: words.label("conditions", car.condition) },
                { label: t("car.f.fuel"), value: words.label("fuel_types", car.fuel_type) },
                { label: t("car.f.transmission"), value: words.label("transmissions", car.transmission) },
                { label: t("car.f.drivetrain"), value: words.label("drivetrains", car.drivetrain) },
                { label: t("car.f.regional"), value: words.label("regional_specs", car.regional_spec) },
                { label: t("car.f.engine"), value: car.engine_capacity_cc ? `${car.engine_capacity_cc} cc` : "—" },
                { label: t("car.f.horsepower"), value: car.horsepower ?? "—" },
                { label: t("car.f.battery"), value: car.battery_kwh ? `${car.battery_kwh} kWh` : "—" },
                { label: t("car.f.mileage"), value: <span dir="ltr">{f.number(car.mileage_km)} km</span> },
                { label: t("car.f.color"), value: car.exterior_color || "—" },
                { label: t("car.f.interiorMaterial"), value: words.label("interior_materials", car.interior_material) },
                { label: t("car.f.seats"), value: car.seats ?? "—" },
                { label: t("car.f.owners"), value: car.previous_owners ?? "—" },
                { label: t("car.f.accidents"), value: words.label("accident_history", car.accident_history) },
                { label: t("car.f.paint"), value: words.label("paint_condition", car.paint_condition) },
                { label: t("car.f.serviceHistory"), value: car.service_history ? t("kit.yes") : t("kit.no") },
                { label: t("car.f.source"), value: words.label("sources", car.source) },
                { label: t("car.f.warrantyUntil"), value: car.warranty_until ? f.date(car.warranty_until) : "—" },
              ]}
            />
            {featureCodes(car).length ? (
              <ul className="flex flex-wrap gap-2">
                {featureCodes(car).map((code) => (
                  <li key={code} className="rounded-full border border-border bg-surface-2 px-3 py-1 text-xs">
                    {featureName.get(code) ?? code}
                  </li>
                ))}
              </ul>
            ) : null}
          </Panel>

          <Panel
            title={t("kit.photos")}
            action={
              manage ? (
                <FormDialog
                  trigger={t("car.addPhoto")}
                  title={t("car.addPhoto")}
                  description={t("car.photoHelp")}
                  path={`/api/v1/catalog/vehicles/${car.id}/photos/`}
                  multipart
                  fields={[
                    { name: "image", label: t("car.photo"), kind: "file", required: true, wide: true },
                    { name: "caption", label: t("car.caption"), kind: "text", wide: true },
                    { name: "is_cover", label: t("car.makeCover"), kind: "checkbox", help: t("car.makeCover") },
                  ]}
                  submit={t("car.upload")}
                />
              ) : null
            }
          >
            {car.photos.length ? (
              <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
                {car.photos.map((photo) => (
                  <li key={photo.id} className="grid gap-2">
                    <span className="relative aspect-[4/3] overflow-hidden rounded-lg bg-surface-2">
                      {/* eslint-disable-next-line @next/next/no-img-element -- backend media */}
                      <img src={photo.url} alt={photo.caption || title} className="absolute inset-0 size-full object-cover" loading="lazy" />
                      {photo.is_cover ? (
                        <span className="absolute start-2 top-2 rounded-full bg-accent px-2 py-0.5 text-[0.7rem] font-semibold text-on-accent">{t("car.cover")}</span>
                      ) : null}
                    </span>
                    {manage ? (
                      <span className="flex flex-wrap gap-1">
                        {!photo.is_cover ? (
                          <ActionButton path={`/api/v1/catalog/vehicles/${car.id}/photos/${photo.id}/cover/`} label={t("car.makeCover")} variant="ghost" />
                        ) : null}
                        <ActionButton
                          method="DELETE"
                          path={`/api/v1/catalog/vehicles/${car.id}/photos/${photo.id}/`}
                          label={t("car.deletePhoto")}
                          confirm={t("car.deletePhotoConfirm")}
                          variant="ghost"
                        />
                      </span>
                    ) : null}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="flex items-center gap-2 text-muted-foreground">
                <CarFront className="size-4" aria-hidden /> {t("car.noPhotos")}
              </p>
            )}
          </Panel>

          <Panel title={t("insp.title")}>
            <DataTable
              caption={t("insp.title")}
              rows={inspections ?? []}
              rowKey={(row) => row.id}
              empty={t("insp.none")}
              columns={[
                { header: t("kit.id"), cell: (row) => <CellLink href={`/staff/inspections/${row.id}`}>#{row.id}</CellLink> },
                { header: t("kit.date"), cell: (row) => f.date(row.completed_at ?? row.created_at) },
                { header: t("insp.score"), cell: (row) => (row.score != null ? `${row.score} · ${row.grade}` : "—") },
                { header: t("insp.code"), cell: (row) => <span dir="ltr">{row.verify_code || "—"}</span> },
                { header: t("kit.status"), cell: (row) => pill("inspection", row.status) },
              ]}
            />
          </Panel>
        </div>

        <div className="grid content-start gap-6">
          <Panel title={t("car.money")}>
            <Details
              items={[
                { label: t("car.f.listPrice"), value: car.list_price ? f.money(car.list_price) : "—" },
                { label: t("car.f.floorPrice"), value: car.floor_price ? f.money(car.floor_price) : "—" },
                { label: t("car.f.costPrice"), value: car.cost_price ? f.money(car.cost_price) : "—" },
                { label: t("car.doctor"), value: car.doctor_score != null ? `${car.doctor_score} · ${car.doctor_grade}` : "—" },
                { label: t("car.listedAt"), value: car.listed_at ? f.date(car.listed_at) : "—" },
                { label: t("car.f.featured"), value: car.is_featured ? t("kit.yes") : t("kit.no") },
              ]}
            />
          </Panel>
          <Panel title={t("kit.history")}>
            <ol className="grid gap-3 text-sm">
              {(history?.statuses ?? []).map((move, index) => (
                <li key={index} className="grid gap-0.5 border-s-2 border-border ps-3">
                  <span className="font-medium">
                    {t(`status.vehicle.${move.from_status}`)} → {t(`status.vehicle.${move.to_status}`)}
                  </span>
                  <span className="text-xs text-muted-foreground">
                    {f.dateTime(move.at)}
                    {move.reason ? ` · ${move.reason}` : ""}
                  </span>
                </li>
              ))}
              {(history?.prices ?? []).map((change, index) => (
                <li key={`p${index}`} className="grid gap-0.5 border-s-2 border-accent/40 ps-3">
                  <span className="font-medium">
                    {change.old_price ? f.money(change.old_price) : "—"} → {change.new_price ? f.money(change.new_price) : "—"}
                  </span>
                  <span className="text-xs text-muted-foreground">{f.dateTime(change.at)}</span>
                </li>
              ))}
            </ol>
          </Panel>
          {car.description_ar || car.description_en ? (
            <Panel title={t("car.description")}>
              <p className="whitespace-pre-line text-sm text-muted-foreground">{ar ? car.description_ar || car.description_en : car.description_en || car.description_ar}</p>
            </Panel>
          ) : null}
        </div>
      </div>
    </div>
  );
}
