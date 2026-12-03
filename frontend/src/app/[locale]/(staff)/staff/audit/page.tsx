import type { Metadata } from "next";

import { LoadError, PageHeader } from "@/components/account/bits";
import { FilterBar } from "@/components/staff/kit";
import { DataTable, Muted, Pager } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import { branchChoices } from "@/lib/staff/choices";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { branchNames, type SearchParams, staffDirectory, staffList } from "@/lib/staff/server";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "audit.title");

interface Entry {
  id: number;
  at: string;
  user_id: number | null;
  role: string;
  branch_id: number | null;
  method: string;
  path: string;
  status_code: number;
  ip_address: string | null;
}

/** Every change made through the API: who, when, what, and whether it worked (system admin). */
export default async function AuditPage({ searchParams, ...props }: LocaleParams & { searchParams: Promise<SearchParams> }) {
  const { t, f, ar, pager } = await staffPage(props, "/staff/audit", "audit");
  const search = await searchParams;
  const [list, branches, branchOptions, team] = await Promise.all([
    staffList<Entry>("audit/", search, ["user_id", "branch_id", "since", "until"], 50),
    branchNames(ar),
    branchChoices(ar),
    staffDirectory(true),
  ]);
  const who = new Map(team.map((m) => [m.user_id, m.full_name || m.email]));
  return (
    <div className="grid gap-6">
      <PageHeader title={t("audit.title")} subtitle={t("audit.subtitle")} />
      <FilterBar
        filters={[
          { name: "user_id", label: t("audit.who"), kind: "select", options: team.map((m) => ({ value: String(m.user_id), label: m.full_name || m.email })) },
          { name: "branch_id", label: t("kit.branch"), kind: "select", options: branchOptions },
          { name: "since", label: t("kit.from"), kind: "date" },
          { name: "until", label: t("kit.to"), kind: "date" },
        ]}
      />
      {!list.ok ? (
        <LoadError>{t("kit.loadError")}</LoadError>
      ) : (
        <>
          <DataTable
            caption={t("audit.title")}
            rows={list.rows}
            rowKey={(row) => row.id}
            empty={t("kit.empty")}
            columns={[
              { header: t("kit.when"), cell: (row) => <span className="whitespace-nowrap">{f.dateTime(row.at)}</span> },
              {
                header: t("audit.who"),
                cell: (row) => (
                  <>
                    {row.user_id ? (who.get(row.user_id) ?? `#${row.user_id}`) : t("audit.anonymous")}
                    <Muted>{row.role && t.has(`roles.${row.role}`) ? t(`roles.${row.role}`) : row.role}</Muted>
                  </>
                ),
              },
              {
                header: t("audit.what"),
                cell: (row) => (
                  <span dir="ltr" className="font-mono text-xs">
                    <strong>{row.method}</strong> {row.path}
                  </span>
                ),
              },
              { header: t("kit.branch"), cell: (row) => (row.branch_id ? (branches.get(row.branch_id) ?? "—") : "—"), hideSm: true },
              {
                header: t("audit.result"),
                cell: (row) => (
                  <span dir="ltr" className={row.status_code >= 400 ? "font-semibold text-destructive" : "text-success"}>
                    {row.status_code}
                  </span>
                ),
              },
              { header: "IP", cell: (row) => <span dir="ltr">{row.ip_address ?? "—"}</span>, hideSm: true },
            ]}
          />
          <Pager pagination={list.pagination} search={search} base="/staff/audit" labels={pager} />
        </>
      )}
    </div>
  );
}
