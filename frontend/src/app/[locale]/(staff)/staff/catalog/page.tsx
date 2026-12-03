import type { Metadata } from "next";

import { PageHeader } from "@/components/account/bits";
import { ImportPanel } from "@/components/staff/import-panel";
import { FormDialog } from "@/components/staff/kit";
import { DataTable, Muted, Panel } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import { enumChoices, featureList } from "@/lib/staff/choices";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { staffGet } from "@/lib/staff/server";
import { makeModelChoices, vocab } from "@/lib/staff/vocab";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "cat.title");

interface Make {
  id: number;
  slug: string;
  name_ar: string;
  name_en: string;
  country: string;
}

const CATEGORIES = ["safety", "comfort", "technology", "multimedia", "exterior", "interior", "performance"] as const;

/** The car vocabulary staff pick from: makes, their models, and the feature list. */
export default async function CatalogPage(props: LocaleParams) {
  const { t, ar, word, may } = await staffPage(props, "/staff/catalog", "catalog");
  const [makes, names, features, words] = await Promise.all([staffGet<Make[]>("catalog/makes/"), makeModelChoices(ar), featureList(), vocab(ar)]);
  const modelsOf = (makeId: number) => names.models.filter((m) => m.group === String(makeId));

  return (
    <div className="grid gap-6">
      <PageHeader
        title={t("cat.title")}
        subtitle={t("cat.subtitle")}
        action={
          <FormDialog
            trigger={t("cat.addMake")}
            title={t("cat.addMake")}
            path="/api/v1/catalog/manage/makes/"
            variant="accent"
            fields={[
              { name: "slug", label: t("cat.slug"), kind: "text", required: true, help: t("cat.slugHelp") },
              { name: "name_ar", label: t("fleet.nameAr"), kind: "text", required: true },
              { name: "name_en", label: t("fleet.nameEn"), kind: "text", required: true },
              { name: "country", label: t("cat.country"), kind: "text" },
            ]}
            submit={t("kit.create")}
          />
        }
      />
      <Panel title={t("imp.title")}>
        <p className="text-sm text-muted-foreground">{t("imp.subtitle")}</p>
        <ImportPanel canStock={may("manageFleet")} />
      </Panel>
      <Panel title={t("cat.makes")}>
        <DataTable
          caption={t("cat.makes")}
          rows={makes ?? []}
          rowKey={(row) => row.id}
          empty={t("kit.empty")}
          columns={[
            {
              header: t("buy.make"),
              cell: (row) => (
                <>
                  <span className="font-medium">{ar ? row.name_ar : row.name_en}</span>
                  <Muted>{row.country}</Muted>
                </>
              ),
            },
            {
              header: t("cat.models"),
              cell: (row) => (
                <span className="text-sm">
                  {modelsOf(row.id)
                    .map((m) => m.label)
                    .join("، ") || "—"}
                </span>
              ),
            },
            {
              header: t("kit.actions"),
              cell: (row) => (
                <FormDialog
                  trigger={t("cat.addModel")}
                  title={`${t("cat.addModel")} — ${ar ? row.name_ar : row.name_en}`}
                  path={`/api/v1/catalog/manage/makes/${row.id}/models/`}
                  fields={[
                    { name: "slug", label: t("cat.slug"), kind: "text", required: true, help: t("cat.slugHelp") },
                    { name: "name_ar", label: t("fleet.nameAr"), kind: "text", required: true },
                    { name: "name_en", label: t("fleet.nameEn"), kind: "text", required: true },
                    { name: "body_type", label: t("buy.body"), kind: "select", options: words.choices("body_types") },
                  ]}
                  submit={t("kit.create")}
                  variant="ghost"
                />
              ),
            },
          ]}
        />
      </Panel>
      <Panel
        title={t("cat.features")}
        action={
          <FormDialog
            trigger={t("cat.addFeature")}
            title={t("cat.addFeature")}
            path="/api/v1/catalog/manage/features/"
            fields={[
              { name: "code", label: t("fleet.code"), kind: "text", required: true, help: t("fleet.codeHelp") },
              { name: "category", label: t("cat.category"), kind: "select", required: true, options: enumChoices(t, "featureCategory", CATEGORIES) },
              { name: "name_ar", label: t("fleet.nameAr"), kind: "text", required: true },
              { name: "name_en", label: t("fleet.nameEn"), kind: "text", required: true },
            ]}
            submit={t("kit.create")}
          />
        }
      >
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {CATEGORIES.map((category) => (
            <div key={category} className="grid content-start gap-2 rounded-xl border border-border p-4">
              <h3 className="font-semibold">{word("featureCategory", category)}</h3>
              <ul className="grid gap-1 text-sm">
                {features
                  .filter((feature) => feature.category === category)
                  .map((feature) => (
                    <li key={feature.code}>{ar ? feature.name_ar : feature.name_en}</li>
                  ))}
              </ul>
            </div>
          ))}
        </div>
      </Panel>
    </div>
  );
}
