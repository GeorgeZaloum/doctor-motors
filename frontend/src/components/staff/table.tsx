import { ArrowLeft, ArrowRight, ChevronLeft, ChevronRight } from "lucide-react";
import type { ReactNode } from "react";

import { Link } from "@/i18n/navigation";
import type { Pagination } from "@/lib/api/envelope";
import type { SearchParams } from "@/lib/staff/server";
import { cn } from "@/lib/utils";

/** Server-rendered building blocks of the staff workspace: tables, pagination, panels, stat tiles. */

export interface Column<T> {
  header: ReactNode;
  cell: (row: T) => ReactNode;
  className?: string;
  /** Hidden on small screens (the first columns stay). */
  hideSm?: boolean;
}

export function DataTable<T>({
  rows,
  columns,
  rowKey,
  empty,
  caption,
}: {
  rows: T[];
  columns: Column<T>[];
  rowKey: (row: T) => string | number;
  empty: ReactNode;
  caption: string;
}) {
  if (!rows.length) {
    return <p className="rounded-xl border border-dashed border-border-strong px-6 py-10 text-center text-muted-foreground">{empty}</p>;
  }
  return (
    <div className="overflow-x-auto rounded-xl border border-border bg-surface shadow-sm">
      <table className="w-full min-w-[40rem] border-collapse text-sm">
        <caption className="sr-only">{caption}</caption>
        <thead className="bg-surface-2 text-xs text-muted-foreground">
          <tr>
            {columns.map((column, index) => (
              <th key={index} scope="col" className={cn("px-4 py-3 text-start font-semibold", column.hideSm && "hidden md:table-cell", column.className)}>
                {column.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {rows.map((row) => (
            <tr key={rowKey(row)} className="align-top transition-colors hover:bg-surface-2/60">
              {columns.map((column, index) => (
                <td key={index} className={cn("px-4 py-3", column.hideSm && "hidden md:table-cell", column.className)}>
                  {column.cell(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Previous / next links that keep the page's filters. */
export function Pager({
  pagination,
  search,
  base,
  labels,
}: {
  pagination: Pagination | null;
  search: SearchParams;
  base: string;
  labels: { previous: string; next: string; page: string };
}) {
  if (!pagination || pagination.pages <= 1) return null;
  const href = (page: number) => {
    const query = new URLSearchParams();
    for (const [key, value] of Object.entries(search)) {
      const one = Array.isArray(value) ? value[0] : value;
      if (one && key !== "page") query.set(key, one);
    }
    if (page > 1) query.set("page", String(page));
    const text = query.toString();
    return `${base}${text ? `?${text}` : ""}`;
  };
  const { page, pages } = pagination;
  const link = "inline-flex h-9 items-center gap-1 rounded-md border border-border-strong bg-surface px-3 text-sm hover:bg-surface-2";
  return (
    <nav aria-label={labels.page} className="flex items-center justify-between gap-3 text-sm">
      <span className="text-muted-foreground" dir="ltr">
        {page} / {pages} · {pagination.count}
      </span>
      <span className="flex gap-2">
        {page > 1 ? (
          <Link href={href(page - 1)} className={link} rel="prev">
            <ChevronRight className="size-4 ltr:hidden" aria-hidden />
            <ChevronLeft className="size-4 rtl:hidden" aria-hidden />
            {labels.previous}
          </Link>
        ) : null}
        {page < pages ? (
          <Link href={href(page + 1)} className={link} rel="next">
            {labels.next}
            <ChevronLeft className="size-4 ltr:hidden" aria-hidden />
            <ChevronRight className="size-4 rtl:hidden" aria-hidden />
          </Link>
        ) : null}
      </span>
    </nav>
  );
}

export function Panel({ title, action, children, className }: { title?: ReactNode; action?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={cn("grid content-start gap-4 rounded-2xl border border-border bg-surface p-5 shadow-sm", className)}>
      {title || action ? (
        <div className="flex flex-wrap items-center justify-between gap-3">
          {title ? <h2 className="font-display text-lg font-semibold">{title}</h2> : <span />}
          {action ? <div className="flex flex-wrap gap-2">{action}</div> : null}
        </div>
      ) : null}
      {children}
    </section>
  );
}

export function Stat({ label, value, hint, tone }: { label: ReactNode; value: ReactNode; hint?: ReactNode; tone?: "accent" | "danger" }) {
  return (
    <div className="grid gap-1 rounded-xl border border-border bg-surface p-4 shadow-sm">
      <span className="text-xs text-muted-foreground">{label}</span>
      <span className={cn("font-display text-2xl font-semibold tabular-nums", tone === "accent" && "text-accent-text", tone === "danger" && "text-destructive")} dir="ltr">
        {value}
      </span>
      {hint ? <span className="text-xs text-muted-foreground">{hint}</span> : null}
    </div>
  );
}

/** Label/value pairs. */
export function Details({ items }: { items: { label: ReactNode; value: ReactNode }[] }) {
  return (
    <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2 xl:grid-cols-3">
      {items.map(({ label, value }, index) => (
        <div key={index} className="grid gap-0.5">
          <dt className="text-xs text-muted-foreground">{label}</dt>
          <dd className="font-medium break-words">{value ?? "—"}</dd>
        </div>
      ))}
    </dl>
  );
}

/** A link inside a table cell. */
export function CellLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link href={href} className="inline-flex min-h-9 items-center font-medium text-foreground underline-offset-4 hover:text-accent-text hover:underline">
      {children}
    </Link>
  );
}

export const Muted = ({ children }: { children: ReactNode }) => <span className="block text-xs text-muted-foreground">{children}</span>;

export function Toolbar({ children }: { children: ReactNode }) {
  return <div className="flex flex-wrap items-center gap-2">{children}</div>;
}

/** "Back to the list" link; the arrow points the reading way back (right in Arabic). */
export function BackLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link href={href} className="inline-flex min-h-11 items-center gap-1.5 justify-self-start text-sm text-muted-foreground hover:text-foreground">
      <ArrowRight className="size-4 ltr:hidden" aria-hidden />
      <ArrowLeft className="size-4 rtl:hidden" aria-hidden />
      {children}
    </Link>
  );
}
