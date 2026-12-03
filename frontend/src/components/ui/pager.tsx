import { ChevronLeft, ChevronRight } from "lucide-react";

import { Link } from "@/i18n/navigation";
import type { Pagination } from "@/lib/api/envelope";
import { cn } from "@/lib/utils";

export type PagerSearch = Record<string, string | string[] | undefined>;

/**
 * Numbered pages for every list on the site (staff and account): "‹ 1 … 4 5 6 … 12 ›" and "41–60 / 231".
 * Plain links that keep the page's other query values, so the browser's back button and shared links work, and
 * the server renders only the one page asked for. `param` lets one screen page two lists independently.
 */
export function Pager({
  pagination,
  search,
  base,
  labels,
  param = "page",
  pageSize = 20,
  hash,
  className,
}: {
  pagination: Pagination | null;
  search: PagerSearch;
  base: string;
  labels: { previous: string; next: string; page: string };
  param?: string;
  pageSize?: number;
  /** A section id to land on (a page with several lists). */
  hash?: string;
  className?: string;
}) {
  if (!pagination || pagination.pages <= 1) return null;
  const { page, pages, count } = pagination;
  const href = (target: number) => {
    const query = new URLSearchParams();
    for (const [key, value] of Object.entries(search)) {
      const one = Array.isArray(value) ? value[0] : value;
      if (one && key !== param) query.set(key, one);
    }
    if (target > 1) query.set(param, String(target));
    const text = query.toString();
    return `${base}${text ? `?${text}` : ""}${hash ? `#${hash}` : ""}`;
  };
  const first = (page - 1) * pageSize + 1;
  const last = Math.min(count, page * pageSize);
  const cell = "inline-flex h-9 min-w-9 items-center justify-center rounded-md px-2.5 text-sm tabular-nums transition-colors";
  const idle = cn(cell, "text-muted-foreground hover:bg-surface-2 hover:text-foreground");

  return (
    <nav aria-label={labels.page} className={cn("flex flex-wrap items-center justify-between gap-3 border-t border-border pt-4", className)}>
      <span className="text-sm text-muted-foreground tabular-nums" dir="ltr">
        {first}–{last} / {count}
      </span>
      <ol className="flex items-center gap-1">
        <li>
          {page > 1 ? (
            <Link href={href(page - 1)} rel="prev" aria-label={labels.previous} className={idle}>
              <ChevronRight className="size-4 ltr:hidden" aria-hidden />
              <ChevronLeft className="size-4 rtl:hidden" aria-hidden />
            </Link>
          ) : (
            <span aria-hidden className={cn(cell, "text-muted-foreground/40")}>
              <ChevronRight className="size-4 ltr:hidden" />
              <ChevronLeft className="size-4 rtl:hidden" />
            </span>
          )}
        </li>
        {pageWindow(page, pages).map((item, index) =>
          item === null ? (
            <li key={`gap-${index}`} aria-hidden className="px-1 text-muted-foreground">
              …
            </li>
          ) : (
            <li key={item}>
              {item === page ? (
                <span aria-current="page" className={cn(cell, "bg-foreground font-semibold text-background")}>
                  {item}
                </span>
              ) : (
                <Link href={href(item)} className={idle}>
                  {item}
                </Link>
              )}
            </li>
          ),
        )}
        <li>
          {page < pages ? (
            <Link href={href(page + 1)} rel="next" aria-label={labels.next} className={idle}>
              <ChevronLeft className="size-4 ltr:hidden" aria-hidden />
              <ChevronRight className="size-4 rtl:hidden" aria-hidden />
            </Link>
          ) : (
            <span aria-hidden className={cn(cell, "text-muted-foreground/40")}>
              <ChevronLeft className="size-4 ltr:hidden" />
              <ChevronRight className="size-4 rtl:hidden" />
            </span>
          )}
        </li>
      </ol>
    </nav>
  );
}

/** 1 … 4 5 6 … 12: the first, the last, and the current page with one neighbour each side (null = a gap). */
export function pageWindow(page: number, pages: number): (number | null)[] {
  const wanted = new Set([1, pages, page - 1, page, page + 1].filter((n) => n >= 1 && n <= pages));
  const sorted = [...wanted].sort((a, b) => a - b);
  const out: (number | null)[] = [];
  sorted.forEach((n, i) => {
    if (i > 0 && n - sorted[i - 1] === 2) out.push(n - 1); // a gap of one page shows the page itself
    else if (i > 0 && n - sorted[i - 1] > 2) out.push(null);
    out.push(n);
  });
  return out;
}

/** The page number a list should read, from the URL (1 when absent or invalid). */
export function pageFrom(search: PagerSearch, param = "page"): number {
  const raw = search[param];
  const value = Number(Array.isArray(raw) ? raw[0] : raw);
  return Number.isInteger(value) && value >= 1 && value <= 9999 ? value : 1;
}
