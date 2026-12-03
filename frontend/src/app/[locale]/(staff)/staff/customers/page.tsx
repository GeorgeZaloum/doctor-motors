import type { Metadata } from "next";

import { LoadError, PageHeader } from "@/components/account/bits";
import { FilterBar, FormDialog } from "@/components/staff/kit";
import { CellLink, DataTable, Muted, Pager } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { type SearchParams, staffList } from "@/lib/staff/server";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "cust.title");

export interface Customer {
  id: number;
  email: string;
  full_name: string;
  phone: string;
  preferred_language: string;
  is_active: boolean;
  date_joined: string;
  profile: {
    national_id: string;
    date_of_birth: string | null;
    city: string;
    address: string;
    driving_license_number: string;
    driving_license_expiry: string | null;
    license_verified: boolean;
    license_verified_at: string | null;
  } | null;
}

/** The customer directory: search by name, email or phone; add a walk-in customer (they get an email to set a password). */
export default async function CustomersPage({ searchParams, ...props }: LocaleParams & { searchParams: Promise<SearchParams> }) {
  const { t, f, pager } = await staffPage(props, "/staff/customers", "customers");
  const search = await searchParams;
  const list = await staffList<Customer>("customers/", search, ["search"]);
  return (
    <div className="grid gap-6">
      <PageHeader
        title={t("cust.title")}
        subtitle={t("cust.subtitle")}
        action={
          <FormDialog
            trigger={t("cust.add")}
            title={t("cust.add")}
            description={t("cust.addHelp")}
            path="/api/v1/customers/"
            variant="accent"
            go="/staff/customers/{id}"
            fields={[
              { name: "full_name", label: t("kit.name"), kind: "text", required: true },
              { name: "email", label: t("kit.email"), kind: "email", required: true },
              { name: "phone", label: t("kit.phone"), kind: "tel" },
            ]}
            submit={t("kit.create")}
          />
        }
      />
      <FilterBar filters={[{ name: "search", label: t("cust.search"), kind: "search" }]} />
      {!list.ok ? (
        <LoadError>{t("kit.loadError")}</LoadError>
      ) : (
        <>
          <DataTable
            caption={t("cust.title")}
            rows={list.rows}
            rowKey={(row) => row.id}
            empty={t("cust.empty")}
            columns={[
              {
                header: t("kit.name"),
                cell: (row) => (
                  <>
                    <CellLink href={`/staff/customers/${row.id}`}>{row.full_name || row.email}</CellLink>
                    <Muted>{t("cust.one", { id: row.id })}</Muted>
                  </>
                ),
              },
              { header: t("kit.email"), cell: (row) => <span dir="ltr">{row.email}</span>, hideSm: true },
              { header: t("kit.phone"), cell: (row) => <span dir="ltr">{row.phone || "—"}</span>, hideSm: true },
              { header: t("cust.city"), cell: (row) => row.profile?.city || "—", hideSm: true },
              {
                header: t("cust.license"),
                cell: (row) =>
                  row.profile?.license_verified ? (
                    <span className="text-success">{t("cust.verified")}</span>
                  ) : row.profile?.driving_license_number ? (
                    t("cust.toVerify")
                  ) : (
                    <Muted>{t("cust.noLicense")}</Muted>
                  ),
              },
              { header: t("cust.joined"), cell: (row) => f.date(row.date_joined), hideSm: true },
            ]}
          />
          <Pager pagination={list.pagination} search={search} base="/staff/customers" labels={pager} />
        </>
      )}
    </div>
  );
}
