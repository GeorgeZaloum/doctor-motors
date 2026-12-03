import type { Metadata } from "next";

import { LoadError, PageHeader } from "@/components/account/bits";
import { FilterBar } from "@/components/staff/kit";
import { CellLink, DataTable, Muted, Pager } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import { branchChoices, statusChoices } from "@/lib/staff/choices";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { branchNames, type SearchParams, staffList } from "@/lib/staff/server";
import type { VehicleRecord } from "@/lib/staff/vehicle-form";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "insp.title");

/** Cars to inspect: drafts by default (a car needs a completed Doctor Check before it is listed), any status on demand. */
export default async function InspectionsPage({ searchParams, ...props }: LocaleParams & { searchParams: Promise<SearchParams> }) {
  const { t, ar, pill, pager, session } = await staffPage(props, "/staff/inspections", "inspections");
  const search = await searchParams;
  const effective = { status: "draft", ...search };
  const [list, branches, branchOptions] = await Promise.all([
    staffList<VehicleRecord>("catalog/vehicles/", effective, ["search", "status", "branch_id"]),
    branchNames(ar),
    branchChoices(ar),
  ]);
  return (
    <div className="grid gap-6">
      <PageHeader title={t("insp.title")} subtitle={t("insp.subtitle")} />
      <FilterBar
        filters={[
          { name: "search", label: t("car.searchHint"), kind: "search" },
          { name: "status", label: t("kit.status"), kind: "select", options: statusChoices(t, "vehicle", ["draft", "available", "maintenance", "reserved"]) },
          ...(session.branchId ? [] : [{ name: "branch_id", label: t("kit.branch"), kind: "select" as const, options: branchOptions }]),
        ]}
      />
      {!list.ok ? (
        <LoadError>{t("kit.loadError")}</LoadError>
      ) : (
        <>
          <DataTable
            caption={t("insp.title")}
            rows={list.rows}
            rowKey={(row) => row.id}
            empty={t("insp.nothing")}
            columns={[
              {
                header: t("kit.car"),
                cell: (car) => (
                  <>
                    <CellLink href={`/staff/cars/${car.id}`}>
                      {ar ? car.make.name_ar : car.make.name_en} {ar ? car.model.name_ar : car.model.name_en} {car.year}
                    </CellLink>
                    <Muted>
                      <span dir="ltr">{car.stock_number}</span>
                    </Muted>
                  </>
                ),
              },
              { header: t("kit.branch"), cell: (car) => branches.get(car.branch_id) ?? "—" },
              { header: t("insp.score"), cell: (car) => (car.doctor_score != null ? `${car.doctor_score} · ${car.doctor_grade}` : t("insp.notYet")) },
              { header: t("kit.status"), cell: (car) => pill("vehicle", car.status) },
              { header: t("kit.actions"), cell: (car) => <CellLink href={`/staff/cars/${car.id}`}>{t("insp.openCar")}</CellLink> },
            ]}
          />
          <Pager pagination={list.pagination} search={search} base="/staff/inspections" labels={pager} />
        </>
      )}
    </div>
  );
}
