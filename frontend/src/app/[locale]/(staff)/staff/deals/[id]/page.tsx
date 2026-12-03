import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { LoadError, PageHeader } from "@/components/account/bits";
import { ActionButton, FormDialog } from "@/components/staff/kit";
import { BackLink, CellLink, Details, Panel, Toolbar } from "@/components/staff/table";
import type { LocaleParams } from "@/i18n/params";
import { enumChoices } from "@/lib/staff/choices";
import { staffPage, staffTitle } from "@/lib/staff/page";
import { branchNames, carNames, customerNames, staffGetOr404 } from "@/lib/staff/server";

export const generateMetadata = (props: LocaleParams): Promise<Metadata> => staffTitle(props, "deal.title");

interface StaffDeal {
  id: number;
  customer_user_id: number;
  vehicle_id: number;
  branch_id: number;
  agent_user_id: number | null;
  status: string;
  payment_type: string;
  list_price: string;
  agreed_price: string | null;
  floor_price: string | null;
  coupon_code: string;
  loyalty_points: number;
  discount_total: string;
  discount_lines: { label_ar?: string; label_en?: string; amount: string }[] | null;
  deposit_credit: string;
  trade_in_credit_id: number | null;
  trade_in_amount: string;
  final_amount: string;
  down_payment: string | null;
  months: number | null;
  annual_rate_percent: string | null;
  plan_id: number | null;
  invoice_id: number | null;
  approval_note: string;
  contract_ar: string;
  contract_en: string;
  signed_at: string | null;
  paid_at: string | null;
  delivered_at: string | null;
  commission_amount: string | null;
  cancel_reason: string;
  created_at: string;
}

const HANDOVER = ["keys", "registration_papers", "doctor_check_report", "features_explained"] as const;

/** One deal: terms (price, coupon, points, trade-in, installments), approval under the floor, contract, payment, handover. */
export default async function DealPage(props: { params: Promise<{ locale: string; id: string }> }) {
  const id = Number((await props.params).id);
  if (!Number.isInteger(id) || id <= 0) notFound();
  const { t, f, ar, pill, may, word } = await staffPage(props, `/staff/deals/${id}`, "deals");
  const deal = await staffGetOr404<StaffDeal>(`sales/deals/${id}/`);
  if (!deal) return <LoadError>{t("kit.loadError")}</LoadError>;
  const [cars, people, branches] = await Promise.all([carNames([deal.vehicle_id], ar), customerNames([deal.customer_user_id], true), branchNames(ar)]);
  const base = `/api/v1/sales/deals/${deal.id}`;
  const draft = deal.status === "draft";
  const open = !["delivered", "cancelled"].includes(deal.status);
  const money = (value: string | null | undefined) => (value == null || value === "" ? "—" : f.money(value));
  const contract = ar ? deal.contract_ar || deal.contract_en : deal.contract_en || deal.contract_ar;

  return (
    <div className="grid gap-6">
      <BackLink href="/staff/deals">{t("deal.title")}</BackLink>
      <PageHeader
        title={
          <span className="flex flex-wrap items-center gap-3">
            {t("deal.one", { id: deal.id })} {pill("deal", deal.status)}
          </span>
        }
        subtitle={`${cars.get(deal.vehicle_id)?.title ?? ""} · ${people.get(deal.customer_user_id) ?? ""}`}
        action={
          <Toolbar>
            {draft ? (
              <FormDialog
                trigger={t("deal.terms")}
                title={t("deal.terms")}
                description={t("deal.termsHelp")}
                path={`${base}/terms/`}
                variant="accent"
                fields={[
                  { name: "agreed_price", label: t("deal.agreed"), kind: "money", value: deal.agreed_price ?? deal.list_price, help: deal.floor_price ? t("deal.floorIs", { floor: f.money(deal.floor_price) }) : undefined },
                  { name: "payment_type", label: t("deal.payment"), kind: "select", options: enumChoices(t, "paymentType", ["full", "installments"]), value: deal.payment_type },
                  { name: "down_payment", label: t("deal.down"), kind: "money", value: deal.down_payment ?? "" },
                  { name: "months", label: t("deal.months"), kind: "number", value: deal.months ? String(deal.months) : "" },
                  { name: "annual_rate_percent", label: t("deal.rate"), kind: "money", value: deal.annual_rate_percent ?? "" },
                  { name: "coupon_code", label: t("deal.coupon"), kind: "text", value: deal.coupon_code },
                  { name: "loyalty_points", label: t("deal.points"), kind: "number", value: deal.loyalty_points ? String(deal.loyalty_points) : "" },
                  { name: "trade_in_credit_id", label: t("deal.tradeIn"), kind: "number", value: deal.trade_in_credit_id ? String(deal.trade_in_credit_id) : "", help: t("deal.tradeInHelp") },
                ]}
                submit={t("kit.save")}
              />
            ) : null}
            {draft ? <ActionButton path={`${base}/request-approval/`} label={t("deal.askApproval")} /> : null}
            {draft ? <ActionButton path={`${base}/contract/`} label={t("deal.contract")} confirm={t("deal.contractConfirm")} variant="accent" /> : null}
            {deal.status === "pending_approval" && may("salesManager") ? (
              <>
                <FormDialog
                  trigger={t("deal.approve")}
                  title={t("deal.approve")}
                  path={`${base}/decision/`}
                  fixed={{ approve: true }}
                  fields={[{ name: "note", label: t("kit.notes"), kind: "textarea" }]}
                  submit={t("deal.approve")}
                  variant="accent"
                />
                <FormDialog
                  trigger={t("deal.reject")}
                  title={t("deal.reject")}
                  path={`${base}/decision/`}
                  fixed={{ approve: false }}
                  fields={[{ name: "note", label: t("kit.reason"), kind: "textarea" }]}
                  submit={t("deal.reject")}
                  variant="destructive"
                />
              </>
            ) : null}
            {deal.status === "paid" ? (
              <FormDialog
                trigger={t("deal.deliver")}
                title={t("deal.deliver")}
                description={t("deal.deliverHelp")}
                path={`${base}/deliver/`}
                transform="deliver"
                variant="accent"
                fields={HANDOVER.map((item) => ({ name: item, label: t(`deal.handover.${item}`), kind: "checkbox" as const, help: t(`deal.handover.${item}`), wide: true }))}
                submit={t("deal.deliver")}
              />
            ) : null}
            {open ? (
              <FormDialog
                trigger={t("deal.cancel")}
                title={t("deal.cancel")}
                description={t("deal.cancelHelp")}
                path={`${base}/cancel/`}
                fields={[{ name: "reason", label: t("kit.reason"), kind: "textarea", required: true }]}
                submit={t("deal.cancel")}
                variant="ghost"
              />
            ) : null}
          </Toolbar>
        }
      />

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_24rem]">
        <div className="grid content-start gap-6">
          <Panel title={t("deal.money")}>
            <Details
              items={[
                { label: t("deal.list"), value: money(deal.list_price) },
                { label: t("deal.agreed"), value: money(deal.agreed_price) },
                { label: t("deal.floor"), value: money(deal.floor_price) },
                { label: t("deal.discounts"), value: money(deal.discount_total) },
                { label: t("deal.depositCredit"), value: money(deal.deposit_credit) },
                { label: t("deal.tradeInAmount"), value: money(deal.trade_in_amount) },
                { label: t("deal.final"), value: <span className="text-lg text-accent-text">{money(deal.final_amount)}</span> },
                { label: t("deal.payment"), value: word("paymentType", deal.payment_type) },
                ...(deal.payment_type === "installments"
                  ? [
                      { label: t("deal.down"), value: money(deal.down_payment) },
                      { label: t("deal.months"), value: deal.months ?? "—" },
                      { label: t("deal.rate"), value: deal.annual_rate_percent ? `${deal.annual_rate_percent}%` : "—" },
                    ]
                  : []),
                { label: t("deal.coupon"), value: deal.coupon_code || "—" },
                { label: t("deal.points"), value: deal.loyalty_points || "—" },
                { label: t("deal.commission"), value: money(deal.commission_amount) },
              ]}
            />
            {deal.discount_lines?.length ? (
              <ul className="grid gap-1 text-sm">
                {deal.discount_lines.map((line, index) => (
                  <li key={index} className="flex justify-between gap-3 border-b border-border py-1">
                    <span>{(ar ? line.label_ar : line.label_en) ?? "—"}</span>
                    <span dir="ltr">−{f.money(line.amount)}</span>
                  </li>
                ))}
              </ul>
            ) : null}
          </Panel>
          {contract ? (
            <Panel title={t("deal.contractText")}>
              <pre className="max-h-96 overflow-auto whitespace-pre-wrap rounded-lg bg-surface-2 p-4 font-sans text-sm leading-7">{contract}</pre>
            </Panel>
          ) : null}
        </div>
        <Panel title={t("kit.details")}>
          <Details
            items={[
              { label: t("kit.car"), value: <CellLink href={`/staff/cars/${deal.vehicle_id}`}>{cars.get(deal.vehicle_id)?.title ?? `#${deal.vehicle_id}`}</CellLink> },
              {
                label: t("kit.customer"),
                value: <CellLink href={`/staff/customers/${deal.customer_user_id}`}>{people.get(deal.customer_user_id) ?? `#${deal.customer_user_id}`}</CellLink>,
              },
              { label: t("kit.branch"), value: branches.get(deal.branch_id) ?? "—" },
              { label: t("kit.created"), value: f.dateTime(deal.created_at) },
              { label: t("deal.signed"), value: deal.signed_at ? f.dateTime(deal.signed_at) : "—" },
              { label: t("deal.paid"), value: deal.paid_at ? f.dateTime(deal.paid_at) : "—" },
              { label: t("deal.delivered"), value: deal.delivered_at ? f.dateTime(deal.delivered_at) : "—" },
              {
                label: t("deal.invoice"),
                value: deal.invoice_id ? (may("seeBilling") ? <CellLink href={`/staff/invoices/${deal.invoice_id}`}>#{deal.invoice_id}</CellLink> : `#${deal.invoice_id}`) : "—",
              },
              { label: t("deal.approvalNote"), value: deal.approval_note || "—" },
              { label: t("deal.cancelReason"), value: deal.cancel_reason || "—" },
            ]}
          />
          {deal.status === "awaiting_signature" ? <p className="rounded-lg bg-amber-500/10 px-3 py-2 text-sm">{t("deal.waitSign")}</p> : null}
          {deal.status === "awaiting_payment" ? <p className="rounded-lg bg-amber-500/10 px-3 py-2 text-sm">{t("deal.waitPay")}</p> : null}
        </Panel>
      </div>
    </div>
  );
}
