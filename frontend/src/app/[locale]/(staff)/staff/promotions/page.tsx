import type { Metadata } from "next";

import { PageHeader } from "@/components/account/bits";
import { ActionButton, FormDialog } from "@/components/staff/kit";
import { DataTable, Muted, Panel, Toolbar } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import type { FieldSpec } from "@/lib/staff/form";
import { branchChoices, enumChoices } from "@/lib/staff/choices";
import { requestTime, staffPage, staffTitle } from "@/lib/staff/page";
import { branchNames, staffList } from "@/lib/staff/server";
import { makeModelChoices, vocab } from "@/lib/staff/vocab";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "promo.title");

interface Rule {
  id: number;
  applies_to: string;
  kind: string;
  value: string;
  max_discount: string | null;
  min_amount: string | null;
  make_id: number | null;
  model_id: number | null;
  body_type: string;
  fuel_type: string;
  condition: string;
  branch_id: number | null;
  min_year: number | null;
  max_year: number | null;
  min_rental_days: number | null;
}

interface Campaign {
  id: number;
  name_ar: string;
  name_en: string;
  description_ar: string;
  description_en: string;
  starts_at: string;
  ends_at: string;
  is_active: boolean;
  stackable: boolean;
  rules: Rule[];
}

interface Coupon {
  id: number;
  code: string;
  description: string;
  applies_to: string;
  kind: string;
  value: string;
  max_discount: string | null;
  min_amount: string | null;
  starts_at: string;
  ends_at: string;
  max_redemptions: number | null;
  per_customer_limit: number | null;
  is_active: boolean;
}

/** Discount campaigns (automatic, by rule) and coupon codes, for sales and rentals. */
export default async function PromotionsPage(props: LocaleParams) {
  const { t, f, ar, pill, word } = await staffPage(props, "/staff/promotions", "promotions");
  const [campaigns, coupons, words, names, branchOptions, branches] = await Promise.all([
    staffList<Campaign>("promotions/campaigns/", {}, [], 100),
    staffList<Coupon>("promotions/coupons/", {}, [], 100),
    vocab(ar),
    makeModelChoices(ar),
    branchChoices(ar),
    branchNames(ar),
  ]);
  const now = requestTime();
  const running = (c: { starts_at: string; ends_at: string; is_active: boolean }) =>
    c.is_active && new Date(c.starts_at).getTime() <= now && new Date(c.ends_at).getTime() > now;

  const ruleFields = (prefix: string): FieldSpec[] => [
    { name: `${prefix}applies_to`, label: t("promo.appliesTo"), kind: "select", required: true, options: enumChoices(t, "appliesTo", ["sale", "rental", "both"]), value: "sale" },
    { name: `${prefix}kind`, label: t("kit.kind"), kind: "select", required: true, options: enumChoices(t, "discountKind", ["percent", "fixed"]), value: "percent" },
    { name: `${prefix}value`, label: t("kit.value"), kind: "money", required: true },
    { name: `${prefix}max_discount`, label: t("promo.maxDiscount"), kind: "money" },
    { name: `${prefix}min_amount`, label: t("promo.minAmount"), kind: "money" },
    { name: `${prefix}make_id`, label: t("buy.make"), kind: "select", integer: true, options: names.makes },
    { name: `${prefix}fuel_type`, label: t("buy.fuel"), kind: "select", options: words.choices("fuel_types") },
    { name: `${prefix}body_type`, label: t("buy.body"), kind: "select", options: words.choices("body_types") },
    { name: `${prefix}condition`, label: t("buy.condition"), kind: "select", options: words.choices("conditions") },
    { name: `${prefix}branch_id`, label: t("kit.branch"), kind: "select", integer: true, options: branchOptions },
    { name: `${prefix}min_rental_days`, label: t("promo.minDays"), kind: "number" },
  ];

  const describe = (rule: Rule) => {
    const parts = [
      rule.kind === "percent" ? `${Number(rule.value)}%` : f.money(rule.value),
      word("appliesTo", rule.applies_to),
      rule.make_id ? names.makeName.get(rule.make_id) : null,
      rule.fuel_type ? words.label("fuel_types", rule.fuel_type) : null,
      rule.body_type ? words.label("body_types", rule.body_type) : null,
      rule.condition ? words.label("conditions", rule.condition) : null,
      rule.branch_id ? branches.get(rule.branch_id) : null,
      rule.min_rental_days ? t("promo.fromDays", { n: rule.min_rental_days }) : null,
      rule.max_discount ? t("promo.upTo", { amount: f.money(rule.max_discount) }) : null,
    ];
    return parts.filter(Boolean).join(" · ");
  };

  return (
    <div className="grid gap-6">
      <PageHeader title={t("promo.title")} subtitle={t("promo.subtitle")} />

      <Panel
        title={t("promo.campaigns")}
        action={
          <FormDialog
            trigger={t("promo.addCampaign")}
            title={t("promo.addCampaign")}
            description={t("promo.campaignHelp")}
            path="/api/v1/promotions/campaigns/"
            variant="accent"
            wide
            transform="campaign"
            fields={[
              { name: "name_ar", label: t("fleet.nameAr"), kind: "text", required: true },
              { name: "name_en", label: t("fleet.nameEn"), kind: "text", required: true },
              { name: "description_ar", label: t("promo.descAr"), kind: "text" },
              { name: "description_en", label: t("promo.descEn"), kind: "text" },
              { name: "starts_at", label: t("kit.from"), kind: "datetime", required: true },
              { name: "ends_at", label: t("kit.to"), kind: "datetime", required: true },
              { name: "is_active", label: t("promo.active"), kind: "checkbox", value: true, help: t("promo.active") },
              { name: "stackable", label: t("promo.stackable"), kind: "checkbox", help: t("promo.stackable") },
              ...ruleFields("rule_"),
            ]}
            submit={t("kit.create")}
          />
        }
      >
        <DataTable
          caption={t("promo.campaigns")}
          rows={campaigns.rows}
          rowKey={(row) => row.id}
          empty={t("promo.noCampaigns")}
          columns={[
            {
              header: t("kit.name"),
              cell: (row) => (
                <>
                  <span className="font-medium">{ar ? row.name_ar : row.name_en}</span>
                  <Muted>
                    {f.date(row.starts_at)} → {f.date(row.ends_at)}
                  </Muted>
                </>
              ),
            },
            {
              header: t("promo.rules"),
              cell: (row) => (
                <ul className="grid gap-1">
                  {row.rules.map((rule) => (
                    <li key={rule.id} className="flex flex-wrap items-center gap-2 text-sm">
                      {describe(rule)}
                      {row.rules.length > 1 ? (
                        <ActionButton method="DELETE" path={`/api/v1/promotions/campaigns/${row.id}/rules/${rule.id}/`} label={t("promo.removeRule")} confirm={t("kit.areYouSure")} variant="ghost" />
                      ) : null}
                    </li>
                  ))}
                </ul>
              ),
            },
            { header: t("kit.status"), cell: (row) => pill("coupon", running(row) ? "active" : "inactive") },
            {
              header: t("kit.actions"),
              cell: (row) => (
                <Toolbar>
                  <FormDialog trigger={t("promo.addRule")} title={t("promo.addRule")} path={`/api/v1/promotions/campaigns/${row.id}/rules/`} fields={ruleFields("")} submit={t("kit.save")} variant="ghost" transform="specs" />
                  <ActionButton
                    method="PATCH"
                    path={`/api/v1/promotions/campaigns/${row.id}/`}
                    body={{ is_active: !row.is_active }}
                    label={row.is_active ? t("promo.turnOff") : t("promo.turnOn")}
                    variant="ghost"
                  />
                </Toolbar>
              ),
            },
          ]}
        />
      </Panel>

      <Panel
        title={t("promo.coupons")}
        action={
          <Toolbar>
            <FormDialog
              trigger={t("promo.addCoupon")}
              title={t("promo.addCoupon")}
              path="/api/v1/promotions/coupons/"
              variant="accent"
              transform="specs"
              fields={[
                { name: "code", label: t("promo.code"), kind: "text", help: t("promo.codeHelp") },
                { name: "description", label: t("inv.description"), kind: "text" },
                ...ruleFields("").slice(0, 5),
                { name: "starts_at", label: t("kit.from"), kind: "datetime", required: true },
                { name: "ends_at", label: t("kit.to"), kind: "datetime", required: true },
                { name: "max_redemptions", label: t("promo.maxUses"), kind: "number" },
                { name: "per_customer_limit", label: t("promo.perCustomer"), kind: "number", value: "1" },
                { name: "stacks_with_campaigns", label: t("promo.stacks"), kind: "checkbox", help: t("promo.stacks") },
              ]}
              submit={t("kit.create")}
            />
            <FormDialog
              trigger={t("promo.batch")}
              title={t("promo.batch")}
              description={t("promo.batchHelp")}
              path="/api/v1/promotions/coupons/batch/"
              transform="specs"
              fields={[
                { name: "count", label: t("promo.count"), kind: "number", required: true, min: 1, max: 500, value: "20" },
                { name: "prefix", label: t("promo.prefix"), kind: "text", value: "DM" },
                { name: "description", label: t("inv.description"), kind: "text" },
                ...ruleFields("").slice(0, 5),
                { name: "starts_at", label: t("kit.from"), kind: "datetime", required: true },
                { name: "ends_at", label: t("kit.to"), kind: "datetime", required: true },
              ]}
              submit={t("kit.create")}
            />
          </Toolbar>
        }
      >
        <DataTable
          caption={t("promo.coupons")}
          rows={coupons.rows}
          rowKey={(row) => row.id}
          empty={t("promo.noCoupons")}
          columns={[
            {
              header: t("promo.code"),
              cell: (row) => (
                <>
                  <span className="font-mono font-semibold" dir="ltr">
                    {row.code}
                  </span>
                  {row.description ? <Muted>{row.description}</Muted> : null}
                </>
              ),
            },
            {
              header: t("kit.value"),
              cell: (row) => (
                <>
                  {row.kind === "percent" ? `${Number(row.value)}%` : f.money(row.value)}
                  <Muted>{word("appliesTo", row.applies_to)}</Muted>
                </>
              ),
            },
            { header: t("kit.to"), cell: (row) => f.date(row.ends_at), hideSm: true },
            { header: t("promo.maxUses"), cell: (row) => row.max_redemptions ?? "∞", hideSm: true },
            { header: t("kit.status"), cell: (row) => pill("coupon", running(row) ? "active" : "inactive") },
            {
              header: t("kit.actions"),
              cell: (row) => (
                <ActionButton
                  path={`/api/v1/promotions/coupons/${row.id}/active/`}
                  body={{ is_active: !row.is_active }}
                  label={row.is_active ? t("promo.turnOff") : t("promo.turnOn")}
                  variant="ghost"
                />
              ),
            },
          ]}
        />
      </Panel>
    </div>
  );
}
