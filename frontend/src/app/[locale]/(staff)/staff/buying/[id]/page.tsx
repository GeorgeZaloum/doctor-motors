import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { LoadError, PageHeader } from "@/components/account/bits";
import { FormDialog } from "@/components/staff/kit";
import { BackLink, CellLink, DataTable, Details, Panel, Toolbar } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { branchNames, customerNames, staffGetOr404 } from "@/lib/staff/server";
import { makeModelChoices, vocab } from "@/lib/staff/vocab";

import type { SellRequest } from "../page";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "buy.title");

/** One sell / trade-in request: see the car and the person's photos, book the inspection, appraise, offer, buy. */
export default async function SellRequestPage(props: { params: Promise<{ locale: string; id: string }> }) {
  const id = Number((await props.params).id);
  if (!Number.isInteger(id) || id <= 0) notFound();
  const { t, f, ar, pill, word, may } = await staffPage(props, `/staff/buying/${id}`, "buying");
  const request = await staffGetOr404<SellRequest>(`acquisitions/requests/${id}/`);
  if (!request) return <LoadError>{t("kit.loadError")}</LoadError>;
  const [names, words, branches, people] = await Promise.all([
    makeModelChoices(ar),
    vocab(ar),
    branchNames(ar),
    customerNames([request.customer_user_id], may("seeCustomers")),
  ]);
  const title = `${names.makeName.get(request.make_id) ?? ""} ${names.modelName.get(request.model_id) ?? ""} ${request.year}`.trim();
  const base = `/api/v1/acquisitions/requests/${request.id}`;
  const s = request.status;
  const canSchedule = ["submitted", "appointment"].includes(s);
  const canAppraise = ["submitted", "appointment", "appraised"].includes(s);
  const canOffer = ["appraised", "offered", "rejected", "expired"].includes(s) && !!request.appraisal;
  const canComplete = s === "accepted";

  return (
    <div className="grid gap-6">
      <BackLink href="/staff/buying">{t("buy.title")}</BackLink>
      <PageHeader
        title={
          <span className="flex flex-wrap items-center gap-3">
            {title} {pill("sell", s)}
          </span>
        }
        subtitle={`${word("purpose", request.purpose)} · ${t("buy.one", { id: request.id })}`}
        action={
          <Toolbar>
            {canSchedule ? (
              <FormDialog
                trigger={t("buy.schedule")}
                title={t("buy.schedule")}
                path={`${base}/schedule/`}
                fields={[{ name: "at", label: t("kit.when"), kind: "datetime", required: true, value: request.appointment_at?.slice(0, 16) ?? "" }]}
                submit={t("kit.save")}
              />
            ) : null}
            {canAppraise ? (
              <FormDialog
                trigger={t("buy.appraise")}
                title={t("buy.appraise")}
                description={t("buy.appraiseHelp")}
                path={`${base}/appraise/`}
                fields={[
                  { name: "mileage_km", label: t("buy.mileage"), kind: "number", required: true, value: String(request.appraisal?.mileage_km ?? request.mileage_km) },
                  { name: "appraised_value", label: t("buy.value"), kind: "money", required: true, value: request.appraisal?.appraised_value ?? "" },
                  { name: "findings", label: t("buy.findings"), kind: "textarea", value: request.appraisal?.findings ?? "" },
                ]}
                submit={t("kit.save")}
                variant={s === "appraised" ? "outline" : "accent"}
              />
            ) : null}
            {canOffer ? (
              <FormDialog
                trigger={t("buy.offer")}
                title={t("buy.offer")}
                description={t("buy.offerHelp")}
                path={`${base}/offer/`}
                fields={[{ name: "amount", label: t("kit.amount"), kind: "money", required: true, value: request.appraisal?.appraised_value ?? "" }]}
                submit={t("buy.send")}
                variant="accent"
              />
            ) : null}
            {canComplete ? (
              <FormDialog
                trigger={t("buy.complete")}
                title={t("buy.complete")}
                description={t("buy.completeHelp")}
                path={`${base}/complete/`}
                fields={[
                  { name: "vin", label: "VIN", kind: "text", required: true },
                  { name: "body_type", label: t("buy.body"), kind: "select", required: true, options: words.choices("body_types") },
                  { name: "drivetrain", label: t("buy.drive"), kind: "select", required: true, options: words.choices("drivetrains") },
                  { name: "exterior_color", label: t("buy.color"), kind: "text", value: request.exterior_color },
                  { name: "engine_capacity_cc", label: t("buy.engine"), kind: "number" },
                  { name: "battery_kwh", label: t("buy.battery"), kind: "money" },
                ]}
                submit={t("buy.complete")}
                variant="accent"
                transform="specs"
              />
            ) : null}
            {request.vehicle_id ? <CellLink href={`/staff/cars/${request.vehicle_id}`}>{t("buy.openCar")}</CellLink> : null}
          </Toolbar>
        }
      />

      <Panel title={t("kit.details")}>
        <Details
          items={[
            { label: t("kit.customer"), value: <CellLink href={`/staff/customers/${request.customer_user_id}`}>{people.get(request.customer_user_id) ?? `#${request.customer_user_id}`}</CellLink> },
            { label: t("kit.branch"), value: branches.get(request.branch_id) ?? "—" },
            { label: t("buy.mileage"), value: `${f.number(request.mileage_km)} ${t("buy.km")}` },
            { label: t("buy.fuel"), value: words.label("fuel_types", request.fuel_type) },
            { label: t("buy.gearbox"), value: words.label("transmissions", request.transmission) },
            { label: t("buy.color"), value: request.exterior_color || "—" },
            { label: t("buy.condition"), value: word("selfCondition", request.self_condition) },
            { label: t("buy.accidents"), value: words.label("accident_history", request.accident_history) },
            { label: t("buy.asking"), value: request.asking_price ? f.money(request.asking_price) : "—" },
            {
              label: t("buy.estimate"),
              value: request.estimate_low && request.estimate_high ? `${f.money(request.estimate_low)} – ${f.money(request.estimate_high)}` : "—",
            },
            { label: t("buy.appointment"), value: request.appointment_at ? f.dateTime(request.appointment_at) : "—" },
            { label: t("kit.created"), value: f.dateTime(request.created_at) },
          ]}
        />
        {request.notes ? <p className="rounded-lg bg-surface-2 p-3 text-sm whitespace-pre-line">{request.notes}</p> : null}
      </Panel>

      <Panel title={t("kit.photos")}>
        {request.photos.length ? (
          <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
            {request.photos.map((src) => (
              <li key={src} className="relative aspect-[4/3] overflow-hidden rounded-lg border border-border bg-surface-2">
                <a href={src} target="_blank" rel="noreferrer">
                  {/* eslint-disable-next-line @next/next/no-img-element -- backend media */}
                  <img src={src} alt={title} className="absolute inset-0 size-full object-cover" loading="lazy" />
                </a>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-muted-foreground">{t("car.noPhotos")}</p>
        )}
      </Panel>

      <Panel title={t("buy.appraisal")}>
        {request.appraisal ? (
          <Details
            items={[
              { label: t("buy.value"), value: f.money(request.appraisal.appraised_value) },
              { label: t("buy.mileage"), value: `${f.number(request.appraisal.mileage_km)} ${t("buy.km")}` },
              { label: t("kit.date"), value: f.dateTime(request.appraisal.created_at) },
              { label: t("buy.findings"), value: request.appraisal.findings || "—" },
            ]}
          />
        ) : (
          <p className="text-sm text-muted-foreground">{t("buy.noAppraisal")}</p>
        )}
      </Panel>

      <Panel title={t("buy.offers")}>
        <DataTable
          caption={t("buy.offers")}
          rows={request.offers}
          rowKey={(row) => row.id}
          empty={t("buy.noOffers")}
          columns={[
            { header: t("kit.amount"), cell: (row) => <span className="font-medium">{f.money(row.amount)}</span> },
            { header: t("kit.created"), cell: (row) => f.dateTime(row.created_at) },
            { header: t("buy.expires"), cell: (row) => f.dateTime(row.expires_at) },
            { header: t("kit.status"), cell: (row) => (t.has(`buy.offerStatus.${row.status}`) ? t(`buy.offerStatus.${row.status}`) : row.status) },
          ]}
        />
      </Panel>
    </div>
  );
}
