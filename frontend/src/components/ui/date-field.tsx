"use client";

import { CalendarDays, ChevronLeft, ChevronRight } from "lucide-react";
import { Popover } from "radix-ui";
import { useId, useMemo, useState } from "react";

import { cn } from "@/lib/utils";

const at = (date: string) => new Date(`${date}T12:00:00Z`);
const iso = (value: Date) => value.toISOString().slice(0, 10);
const monthStart = (date: string) => `${date.slice(0, 7)}-01`;
const shiftMonth = (first: string, by: number) => {
  const value = at(first);
  value.setUTCMonth(value.getUTCMonth() + by);
  return iso(value);
};

/**
 * A date box that opens a month calendar (the way car-rental sites do it). Days before `min`, after `max` or
 * refused by `closed` are greyed and cannot be picked; `closedNote` explains why under the calendar.
 * Weeks start on Saturday, as calendars in the region do.
 */
export function DateField({
  label,
  value,
  onChange,
  min,
  max,
  closed,
  closedNote,
  locale,
  labels,
}: {
  label: string;
  value: string;
  onChange: (date: string) => void;
  min: string;
  max: string;
  closed?: (date: string) => boolean;
  closedNote?: string;
  locale: string;
  labels: { previous: string; next: string };
}) {
  const id = useId();
  const [open, setOpen] = useState(false);
  const [month, setMonth] = useState(monthStart(value));
  const tag = locale === "ar" ? "ar-SY-u-nu-latn" : "en-GB";
  const fmt = useMemo(
    () => ({
      box: new Intl.DateTimeFormat(tag, { weekday: "short", day: "numeric", month: "numeric", timeZone: "UTC" }),
      title: new Intl.DateTimeFormat(tag, { month: "long", year: "numeric", timeZone: "UTC" }),
      weekday: new Intl.DateTimeFormat(tag, { weekday: "narrow", timeZone: "UTC" }),
    }),
    [tag],
  );

  // Saturday-first grid: blanks before the 1st, then every day of the month.
  const first = at(month);
  const lead = (first.getUTCDay() + 1) % 7;
  const length = new Date(Date.UTC(first.getUTCFullYear(), first.getUTCMonth() + 1, 0)).getUTCDate();
  const cells = [...Array.from({ length: lead }, () => null), ...Array.from({ length }, (_, i) => iso(new Date(Date.UTC(first.getUTCFullYear(), first.getUTCMonth(), i + 1))))];
  const weekdays = Array.from({ length: 7 }, (_, i) => fmt.weekday.format(new Date(Date.UTC(2026, 0, 3 + i)))); // 3 Jan 2026 is a Saturday
  const blocked = (date: string) => date < min || date > max || Boolean(closed?.(date));
  const canBack = month > monthStart(min);
  const canNext = month < monthStart(max);

  return (
    <div className="grid min-w-0 gap-1.5">
      <label htmlFor={id} className="text-xs font-semibold text-muted-foreground">
        {label}
      </label>
      <Popover.Root
        open={open}
        onOpenChange={(next) => {
          setOpen(next);
          if (next) setMonth(monthStart(value));
        }}
      >
        <Popover.Trigger asChild>
          <button
            id={id}
            type="button"
            className="flex h-11 w-full items-center gap-2 rounded-lg border border-border-strong bg-background/60 px-3 text-start text-sm shadow-sm transition-colors hover:border-ring/60 focus-visible:border-ring focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-ring/25"
          >
            <CalendarDays aria-hidden className="size-4 shrink-0 text-accent-text" />
            <span className="truncate">{fmt.box.format(at(value))}</span>
          </button>
        </Popover.Trigger>
        <Popover.Portal>
          <Popover.Content
            align="start"
            sideOffset={6}
            className="z-50 w-[19.5rem] rounded-xl border border-border bg-surface p-3 text-foreground shadow-xl data-[state=open]:animate-in data-[state=open]:fade-in-0 data-[state=open]:zoom-in-95"
          >
            <div className="mb-2 flex items-center justify-between">
              <button
                type="button"
                aria-label={labels.previous}
                disabled={!canBack}
                onClick={() => setMonth(shiftMonth(month, -1))}
                className="grid size-9 place-items-center rounded-full hover:bg-surface-2 disabled:opacity-30"
              >
                <ChevronRight aria-hidden className="size-4 ltr:rotate-180" />
              </button>
              <span className="text-sm font-semibold">{fmt.title.format(first)}</span>
              <button
                type="button"
                aria-label={labels.next}
                disabled={!canNext}
                onClick={() => setMonth(shiftMonth(month, 1))}
                className="grid size-9 place-items-center rounded-full hover:bg-surface-2 disabled:opacity-30"
              >
                <ChevronLeft aria-hidden className="size-4 ltr:rotate-180" />
              </button>
            </div>
            <div className="grid grid-cols-7 gap-1 text-center text-xs text-muted-foreground" aria-hidden>
              {weekdays.map((day, i) => (
                <span key={i} className="py-1">
                  {day}
                </span>
              ))}
            </div>
            <div className="grid grid-cols-7 gap-1" role="grid">
              {cells.map((date, i) =>
                date ? (
                  <button
                    key={date}
                    type="button"
                    disabled={blocked(date)}
                    aria-pressed={date === value}
                    onClick={() => {
                      onChange(date);
                      setOpen(false);
                    }}
                    className={cn(
                      "grid aspect-square place-items-center rounded-lg text-sm tabular-nums transition-colors",
                      date === value ? "bg-accent font-semibold text-on-accent" : "hover:bg-surface-2",
                      blocked(date) && "cursor-not-allowed text-muted-foreground/35 hover:bg-transparent",
                    )}
                  >
                    {Number(date.slice(8))}
                  </button>
                ) : (
                  <span key={`blank-${i}`} />
                ),
              )}
            </div>
            {closedNote ? <p className="mt-3 border-t border-border pt-2 text-xs text-muted-foreground">{closedNote}</p> : null}
          </Popover.Content>
        </Popover.Portal>
      </Popover.Root>
    </div>
  );
}
