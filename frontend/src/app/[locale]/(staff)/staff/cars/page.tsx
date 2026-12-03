import { CarFront } from "lucide-react";
import type { Metadata } from "next";

import { LoadError, PageHeader } from "@/components/account/bits";
import { FilterBar, FormDialog } from "@/components/staff/kit";
import { CellLink, DataTable, Muted, Pager } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import { branchChoices, featureChoices, statusChoices, VEHICLE_STATUSES } from "@/lib/staff/choices";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { branchNames, type SearchParams, staffList } from "@/lib/staff/server";
import type { VehicleRecord } from "@/lib/staff/vehicle-form";
import { vehicleFields } from "@/lib/staff/vehicle-form";
import { makeModelChoices, vocab } from "@/lib/staff/vocab";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "car.title");

/** Every car of the company (branch staff see their branch): search, filters, add a car. */
export default async function CarsPage({ searchParams, ...props }: LocaleParams & { searchParams: Promise<SearchParams> }) {
  const { t, f, ar, pill, may, pager, word, session } = await staffPage(props, "/staff/cars", "cars");
  const search = await searchParams;
  const [list, branches, words, branchOptions] = await Promise.all([
    staffList<VehicleRecord>("catalog/vehicles/", search, ["search", "status", "usage", "branch_id"]),
    branchNames(ar),
    vocab(ar),
    branchChoices(ar),
  ]);
  const canAdd = may("manageFleet");
  const addForm = canAdd
    ? (async () => {
        const [mm, features] = await Promise.all([makeModelChoices(ar), featureChoices(ar)]);
        return vehicleFields({ t, vocab: words, makes: mm.makes, models: mm.models, branches: branchOptions, features });
      })()
    : null;

  return (
    <div className="grid gap-6">
      <PageHeader
        title={t("car.title")}
        subtitle={t("car.subtitle")}
        action={
          addForm ? (
            <FormDialog
              trigger={t("car.add")}
              title={t("car.add")}
              description={t("car.addHelp")}
              path="/api/v1/catalog/vehicles/"
              fields={await addForm}
              submit={t("kit.create")}
              variant="accent"
              go="/staff/cars/{id}"
              wide
            />
          ) : null
        }
      />
      <FilterBar
        filters={[
          { name: "search", label: t("car.searchHint"), kind: "search" },
          { name: "status", label: t("kit.status"), kind: "select", options: statusChoices(t, "vehicle", VEHICLE_STATUSES) },
          { name: "usage", label: t("car.f.usage"), kind: "select", options: words.choices("usages") },
          ...(session.branchId ? [] : [{ name: "branch_id", label: t("kit.branch"), kind: "select" as const, options: branchOptions }]),
        ]}
      />
      {!list.ok ? (
        <LoadError>{t("kit.loadError")}</LoadError>
      ) : (
        <>
          <DataTable
            caption={t("car.title")}
            rows={list.rows}
            rowKey={(row) => row.id}
            empty={t("car.empty")}
            columns={[
              {
                header: t("kit.car"),
                cell: (car) => (
                  <div className="flex items-center gap-3">
                    <span className="relative grid size-12 shrink-0 place-items-center overflow-hidden rounded-lg bg-surface-2">
                      {car.cover_photo ? (
                        // eslint-disable-next-line @next/next/no-img-element -- backend media
                        <img src={car.cover_photo} alt="" className="absolute inset-0 size-full object-cover" loading="lazy" />
                      ) : (
                        <CarFront className="size-5 text-muted-foreground" aria-hidden />
                      )}
                    </span>
                    <span className="min-w-0">
                      <CellLink href={`/staff/cars/${car.id}`}>
                        {ar ? car.make.name_ar : car.make.name_en} {ar ? car.model.name_ar : car.model.name_en} {car.year}
                      </CellLink>
                      <Muted>
                        <span dir="ltr">{car.stock_number}</span>
                        {car.trim ? ` · ${car.trim}` : ""}
                      </Muted>
                    </span>
                  </div>
                ),
              },
              { header: t("car.f.usage"), cell: (car) => word("usage", car.usage), hideSm: true },
              { header: t("kit.branch"), cell: (car) => branches.get(car.branch_id) ?? "—", hideSm: true },
              { header: t("car.f.mileage"), cell: (car) => <span dir="ltr">{f.number(car.mileage_km)} km</span>, hideSm: true },
              { header: t("kit.price"), cell: (car) => (car.list_price ? f.money(car.list_price) : "—") },
              { header: t("car.doctor"), cell: (car) => (car.doctor_score != null ? `${car.doctor_score} · ${car.doctor_grade ?? ""}` : "—"), hideSm: true },
              { header: t("kit.status"), cell: (car) => pill("vehicle", car.status) },
            ]}
          />
          <Pager pagination={list.pagination} search={search} base="/staff/cars" labels={pager} />
        </>
      )}
    </div>
  );
}
