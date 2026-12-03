import type { Metadata } from "next";

import { LoadError, PageHeader } from "@/components/account/bits";
import { ActionButton, FilterBar, FormDialog } from "@/components/staff/kit";
import { DataTable, Muted, Pager, Toolbar } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import { STAFF_ROLES } from "@/lib/auth/claims";
import { branchChoices } from "@/lib/staff/choices";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { branchNames, type SearchParams, staffList } from "@/lib/staff/server";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "acc.title");

interface Member {
  user_id: number;
  email: string;
  full_name: string;
  phone: string;
  role: string;
  branch_id: number | null;
  is_active: boolean;
  invitation_pending: boolean;
  created_at: string;
}

/** Staff accounts (system admin): invite, change role or branch, suspend, restore, remove. */
export default async function StaffAccountsPage({ searchParams, ...props }: LocaleParams & { searchParams: Promise<SearchParams> }) {
  const { t, f, ar, pill, pager, session } = await staffPage(props, "/staff/staff", "staff");
  const search = await searchParams;
  const [list, branches, branchOptions] = await Promise.all([staffList<Member>("staff/", search, ["role", "branch_id", "search"]), branchNames(ar), branchChoices(ar)]);
  const roleOptions = STAFF_ROLES.map((role) => ({ value: role, label: t(`roles.${role}`) }));
  return (
    <div className="grid gap-6">
      <PageHeader
        title={t("acc.title")}
        subtitle={t("acc.subtitle")}
        action={
          <FormDialog
            trigger={t("acc.invite")}
            title={t("acc.invite")}
            description={t("acc.inviteHelp")}
            path="/api/v1/staff/"
            variant="accent"
            fields={[
              { name: "full_name", label: t("kit.name"), kind: "text", required: true },
              { name: "email", label: t("kit.email"), kind: "email", required: true },
              { name: "phone", label: t("kit.phone"), kind: "tel" },
              { name: "role", label: t("acc.role"), kind: "select", required: true, options: roleOptions },
              { name: "branch_id", label: t("kit.branch"), kind: "select", integer: true, options: branchOptions, help: t("acc.branchHelp") },
            ]}
            submit={t("acc.send")}
          />
        }
      />
      <FilterBar
        filters={[
          { name: "search", label: t("kit.search"), kind: "search" },
          { name: "role", label: t("acc.role"), kind: "select", options: roleOptions },
          { name: "branch_id", label: t("kit.branch"), kind: "select", options: branchOptions },
        ]}
      />
      {!list.ok ? (
        <LoadError>{t("kit.loadError")}</LoadError>
      ) : (
        <>
          <DataTable
            caption={t("acc.title")}
            rows={list.rows}
            rowKey={(row) => row.user_id}
            empty={t("kit.empty")}
            columns={[
              {
                header: t("kit.name"),
                cell: (row) => (
                  <>
                    <span className="font-medium">{row.full_name || row.email}</span>
                    <Muted>
                      <span dir="ltr">{row.email}</span>
                    </Muted>
                  </>
                ),
              },
              { header: t("acc.role"), cell: (row) => t(`roles.${row.role}`) },
              { header: t("kit.branch"), cell: (row) => (row.branch_id ? (branches.get(row.branch_id) ?? "—") : t("allBranches")) },
              { header: t("kit.created"), cell: (row) => f.date(row.created_at), hideSm: true },
              { header: t("kit.status"), cell: (row) => pill("account", row.invitation_pending ? "invited" : row.is_active ? "active" : "suspended") },
              {
                header: t("kit.actions"),
                cell: (row) =>
                  row.user_id === session.userId ? (
                    <Muted>{t("acc.you")}</Muted>
                  ) : (
                    <Toolbar>
                      <FormDialog
                        trigger={t("acc.change")}
                        title={`${t("acc.change")} — ${row.full_name || row.email}`}
                        method="PATCH"
                        path={`/api/v1/staff/${row.user_id}/`}
                        fields={[
                          { name: "role", label: t("acc.role"), kind: "select", required: true, options: roleOptions, value: row.role },
                          { name: "branch_id", label: t("kit.branch"), kind: "select", integer: true, options: branchOptions, value: row.branch_id ? String(row.branch_id) : "", help: t("acc.branchHelp") },
                        ]}
                        submit={t("kit.save")}
                        variant="ghost"
                      />
                      {row.is_active ? (
                        <ActionButton path={`/api/v1/staff/accounts/${row.user_id}/suspend/`} label={t("acc.suspend")} confirm={t("acc.suspendConfirm")} variant="ghost" />
                      ) : (
                        <ActionButton path={`/api/v1/staff/accounts/${row.user_id}/restore/`} label={t("acc.restore")} variant="ghost" />
                      )}
                      <ActionButton method="DELETE" path={`/api/v1/staff/${row.user_id}/`} label={t("acc.remove")} confirm={t("acc.removeConfirm")} variant="ghost" />
                    </Toolbar>
                  ),
              },
            ]}
          />
          <Pager pagination={list.pagination} search={search} base="/staff/staff" labels={pager} />
        </>
      )}
    </div>
  );
}
