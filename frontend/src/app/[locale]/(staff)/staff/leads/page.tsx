import type { Metadata } from "next";

import { LoadError, PageHeader } from "@/components/account/bits";
import { FilterBar, FormDialog } from "@/components/staff/kit";
import { CellLink, DataTable, Muted, Pager } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import { branchChoices, enumChoices, statusChoices } from "@/lib/staff/choices";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { branchNames, carNames, type SearchParams, staffDirectory, staffList } from "@/lib/staff/server";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "lead.title");

interface Lead {
  id: number;
  branch_id: number;
  customer_user_id: number | null;
  vehicle_id: number | null;
  full_name: string;
  phone: string;
  email: string;
  message: string;
  source: string;
  status: string;
  assigned_user_id: number | null;
  notes: string;
  lost_reason: string;
  created_at: string;
}

const STATUSES = ["new", "contacted", "test_drive", "negotiating", "won", "lost"] as const;
const SOURCES = ["walk_in", "phone", "whatsapp", "referral", "social", "website"] as const;

/** Sales leads: website enquiries and walk-ins; follow up, assign, close as won or lost. */
export default async function LeadsPage({ searchParams, ...props }: LocaleParams & { searchParams: Promise<SearchParams> }) {
  const { t, f, ar, pill, pager, word, session } = await staffPage(props, "/staff/leads", "leads");
  const search = await searchParams;
  const [list, branches, branchOptions, team] = await Promise.all([
    staffList<Lead>("sales/leads/", search, ["status", "mine"]),
    branchNames(ar),
    branchChoices(ar, "sales"),
    staffDirectory(session.role === "system_admin"),
  ]);
  const cars = await carNames(list.rows.map((row) => row.vehicle_id), ar);
  const agents = team.filter((m) => ["sales_agent", "sales_manager"].includes(m.role));
  const agentName = new Map(team.map((m) => [m.user_id, m.full_name || m.email]));
  const statusOptions = statusChoices(t, "lead", STATUSES);

  return (
    <div className="grid gap-6">
      <PageHeader
        title={t("lead.title")}
        subtitle={t("lead.subtitle")}
        action={
          <FormDialog
            trigger={t("lead.add")}
            title={t("lead.add")}
            path="/api/v1/sales/leads/"
            variant="accent"
            fields={[
              { name: "full_name", label: t("kit.name"), kind: "text", required: true },
              { name: "phone", label: t("kit.phone"), kind: "tel", required: true },
              { name: "email", label: t("kit.email"), kind: "email" },
              { name: "source", label: t("lead.source"), kind: "select", required: true, options: enumChoices(t, "source", SOURCES), value: "walk_in" },
              { name: "branch_id", label: t("kit.branch"), kind: "select", required: true, integer: true, options: branchOptions, value: session.branchId ? String(session.branchId) : "" },
              { name: "vehicle_id", label: t("lead.carNo"), kind: "number", help: t("lead.carNoHelp") },
              { name: "message", label: t("lead.message"), kind: "textarea" },
            ]}
            submit={t("kit.create")}
          />
        }
      />
      <FilterBar
        filters={[
          { name: "status", label: t("kit.status"), kind: "select", options: statusOptions },
          { name: "mine", label: t("kit.mine"), kind: "select", options: [{ value: "true", label: t("kit.yes") }] },
        ]}
      />
      {!list.ok ? (
        <LoadError>{t("kit.loadError")}</LoadError>
      ) : (
        <>
          <DataTable
            caption={t("lead.title")}
            rows={list.rows}
            rowKey={(row) => row.id}
            empty={t("lead.empty")}
            columns={[
              {
                header: t("kit.name"),
                cell: (row) => (
                  <>
                    <span className="font-medium">{row.full_name}</span>
                    <Muted>
                      <span dir="ltr">{row.phone}</span>
                      {row.email ? ` · ${row.email}` : ""}
                    </Muted>
                    {row.message ? <Muted>“{row.message.slice(0, 120)}”</Muted> : null}
                  </>
                ),
              },
              {
                header: t("kit.car"),
                cell: (row) => (row.vehicle_id ? <CellLink href={`/staff/cars/${row.vehicle_id}`}>{cars.get(row.vehicle_id)?.title ?? `#${row.vehicle_id}`}</CellLink> : "—"),
                hideSm: true,
              },
              { header: t("lead.source"), cell: (row) => word("source", row.source), hideSm: true },
              { header: t("kit.branch"), cell: (row) => branches.get(row.branch_id) ?? "—", hideSm: true },
              {
                header: t("kit.agent"),
                cell: (row) => (row.assigned_user_id ? (agentName.get(row.assigned_user_id) ?? (row.assigned_user_id === session.userId ? t("lead.me") : `#${row.assigned_user_id}`)) : t("kit.unassigned")),
                hideSm: true,
              },
              { header: t("kit.created"), cell: (row) => f.date(row.created_at), hideSm: true },
              {
                header: t("kit.status"),
                cell: (row) => (
                  <>
                    {pill("lead", row.status)}
                    {row.notes ? <Muted>{row.notes.slice(0, 80)}</Muted> : null}
                  </>
                ),
              },
              {
                header: t("kit.actions"),
                cell: (row) => (
                  <FormDialog
                    trigger={t("lead.update")}
                    title={`${t("lead.update")} — ${row.full_name}`}
                    method="PATCH"
                    path={`/api/v1/sales/leads/${row.id}/`}
                    fields={[
                      { name: "status", label: t("kit.status"), kind: "select", options: statusOptions, value: row.status },
                      ...(agents.length
                        ? [
                            {
                              name: "assigned_user_id",
                              label: t("kit.agent"),
                              kind: "select" as const,
                              integer: true,
                              options: agents.map((m) => ({ value: String(m.user_id), label: m.full_name || m.email })),
                              value: row.assigned_user_id ? String(row.assigned_user_id) : "",
                            },
                          ]
                        : []),
                      { name: "notes", label: t("kit.notes"), kind: "textarea", value: row.notes },
                      { name: "lost_reason", label: t("lead.lostReason"), kind: "text", value: row.lost_reason, help: t("lead.lostHelp") },
                    ]}
                    submit={t("kit.save")}
                    variant="ghost"
                  />
                ),
              },
            ]}
          />
          <Pager pagination={list.pagination} search={search} base="/staff/leads" labels={pager} />
        </>
      )}
    </div>
  );
}
