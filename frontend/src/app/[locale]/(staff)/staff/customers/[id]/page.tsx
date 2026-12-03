import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { LoadError, PageHeader } from "@/components/account/bits";
import { ActionButton, FormDialog } from "@/components/staff/kit";
import { BackLink, CellLink, DataTable, Details, Muted, Panel, Toolbar } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { branchNames, staffGet, staffGetOr404, staffList } from "@/lib/staff/server";

import type { Customer } from "../page";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "cust.title");

interface Doc {
  id: number;
  kind: string;
  created_at: string;
}

interface Loyalty {
  balance: number;
  point_value: string;
  entries: { points: number; reason: string; note: string; at: string }[];
}

interface InvoiceRow {
  id: number;
  number: string;
  kind: string;
  status: string;
  branch_id: number;
  total: string;
  balance: string;
  issue_date: string;
}

/** One customer: profile and licence, identity scans (private download), loyalty points, invoices. */
export default async function CustomerPage(props: { params: Promise<{ locale: string; id: string }> }) {
  const id = Number((await props.params).id);
  if (!Number.isInteger(id) || id <= 0) notFound();
  const { t, f, ar, pill, may, word } = await staffPage(props, `/staff/customers/${id}`, "customers");
  const person = await staffGetOr404<Customer>(`customers/${id}/`);
  if (!person) return <LoadError>{t("kit.loadError")}</LoadError>;
  const canPoints = may("runOffers");
  const [docs, loyalty, invoices, branches] = await Promise.all([
    staffGet<Doc[]>(`customers/${id}/documents/`),
    canPoints ? staffGet<Loyalty>(`promotions/loyalty/${id}/`) : Promise.resolve(null),
    may("seeBilling") ? staffList<InvoiceRow>("billing/invoices/", { customer_user_id: String(id) }, ["customer_user_id"], 50) : Promise.resolve(null),
    branchNames(ar),
  ]);
  const p = person.profile;

  return (
    <div className="grid gap-6">
      <BackLink href="/staff/customers">{t("cust.title")}</BackLink>
      <PageHeader
        title={person.full_name || person.email}
        subtitle={t("cust.one", { id: person.id })}
        action={
          <Toolbar>
            {may("verifyLicense") && p?.driving_license_number && !p.license_verified ? (
              <ActionButton path={`/api/v1/customers/${id}/verify-license/`} label={t("cust.verify")} confirm={t("cust.verifyConfirm")} variant="accent" />
            ) : null}
            {canPoints ? (
              <FormDialog
                trigger={t("cust.points")}
                title={t("cust.points")}
                description={t("cust.pointsHelp")}
                path={`/api/v1/promotions/loyalty/${id}/`}
                fields={[
                  { name: "points", label: t("cust.pointsN"), kind: "number", required: true, min: -1000000 },
                  { name: "note", label: t("kit.notes"), kind: "text", required: true },
                ]}
                submit={t("kit.save")}
              />
            ) : null}
          </Toolbar>
        }
      />

      <Panel title={t("kit.details")}>
        <Details
          items={[
            { label: t("kit.email"), value: <span dir="ltr">{person.email}</span> },
            { label: t("kit.phone"), value: <span dir="ltr">{person.phone || "—"}</span> },
            { label: t("cust.lang"), value: person.preferred_language === "ar" ? "العربية" : "English" },
            { label: t("cust.joined"), value: f.date(person.date_joined) },
            { label: t("cust.city"), value: p?.city || "—" },
            { label: t("cust.address"), value: p?.address || "—" },
            { label: t("cust.nationalId"), value: p?.national_id || "—" },
            { label: t("cust.birth"), value: p?.date_of_birth ? f.date(p.date_of_birth) : "—" },
            { label: t("cust.licenseNo"), value: p?.driving_license_number || "—" },
            { label: t("cust.licenseExpiry"), value: p?.driving_license_expiry ? f.date(p.driving_license_expiry) : "—" },
            {
              label: t("cust.license"),
              value: p?.license_verified ? (
                <span className="text-success">
                  {t("cust.verified")} {p.license_verified_at ? `· ${f.date(p.license_verified_at)}` : ""}
                </span>
              ) : (
                t("cust.notVerified")
              ),
            },
            { label: t("cust.active"), value: person.is_active ? t("kit.yes") : t("kit.no") },
          ]}
        />
      </Panel>

      <div className="grid gap-6 xl:grid-cols-2">
        <Panel title={t("cust.documents")}>
          {docs?.length ? (
            <ul className="grid gap-2">
              {docs.map((doc) => (
                <li key={doc.id} className="flex items-center justify-between gap-3 rounded-lg border border-border px-3 py-2 text-sm">
                  <span>
                    {t.has(`cust.doc.${doc.kind}`) ? t(`cust.doc.${doc.kind}`) : doc.kind}
                    <Muted>{f.dateTime(doc.created_at)}</Muted>
                  </span>
                  <a className="text-accent-text underline-offset-4 hover:underline" href={`/api/v1/customers/${id}/documents/${doc.id}/file/`} target="_blank" rel="noreferrer">
                    {t("cust.download")}
                  </a>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-muted-foreground">{t("cust.noDocs")}</p>
          )}
        </Panel>

        {loyalty ? (
          <Panel title={t("cust.loyalty")}>
            <p className="text-sm">
              {t("cust.balance", { n: loyalty.balance })} · <span dir="ltr">{f.money(Number(loyalty.point_value) * loyalty.balance)}</span>
            </p>
            <DataTable
              caption={t("cust.loyalty")}
              rows={loyalty.entries}
              rowKey={(row) => `${row.at}-${row.points}`}
              empty={t("cust.noPoints")}
              columns={[
                { header: t("kit.date"), cell: (row) => f.dateTime(row.at) },
                { header: t("cust.pointsN"), cell: (row) => <span dir="ltr">{row.points > 0 ? `+${row.points}` : row.points}</span> },
                { header: t("kit.notes"), cell: (row) => row.note || row.reason },
              ]}
            />
          </Panel>
        ) : null}
      </div>

      {invoices ? (
        <Panel title={t("inv.title")}>
          <DataTable
            caption={t("inv.title")}
            rows={invoices.rows}
            rowKey={(row) => row.id}
            empty={t("inv.empty")}
            columns={[
              { header: t("inv.number"), cell: (row) => <CellLink href={`/staff/invoices/${row.id}`}>{row.number}</CellLink> },
              { header: t("kit.kind"), cell: (row) => word("invoiceKind", row.kind) },
              { header: t("kit.branch"), cell: (row) => branches.get(row.branch_id) ?? "—", hideSm: true },
              { header: t("kit.date"), cell: (row) => f.date(row.issue_date), hideSm: true },
              { header: t("kit.total"), cell: (row) => f.money(row.total) },
              { header: t("inv.balance"), cell: (row) => f.money(row.balance) },
              { header: t("kit.status"), cell: (row) => pill("invoice", row.status) },
            ]}
          />
        </Panel>
      ) : null}
    </div>
  );
}
