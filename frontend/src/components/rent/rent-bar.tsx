"use client";

import { Search } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useMemo, useState, useTransition } from "react";

import { Button } from "@/components/ui/button";
import { DateField } from "@/components/ui/date-field";
import { FilterSelect } from "@/components/ui/filter-select";
import { useRouter } from "@/i18n/navigation";
import { addDays, businessNow, type OpeningHours, pythonWeekday, slotsFor } from "@/lib/branch-time";
import { type RentBrowse, rentalDays, rentBrowseHref } from "@/lib/rent-query";

const DAYS_AHEAD = 120;

export interface BarBranch {
  id: number;
  label: string;
  hours: OpeningHours[];
}

/**
 * The rental search, laid out like the big car-rental sites: where, pick-up date and time, return date and
 * time, one button. Dates come from a calendar; times are dropdowns listing only hours the branch is open,
 * so whatever is chosen can be booked. Closed days are greyed in the calendar, and a line says why.
 */
export function RentBar({ branches, allHours, browse }: { branches: BarBranch[]; allHours: OpeningHours[]; browse: RentBrowse }) {
  const t = useTranslations("Rent.bar");
  const locale = useLocale();
  const router = useRouter();
  const [pending, start] = useTransition();
  const now = useMemo(() => businessNow(), []);
  const [branch, setBranch] = useState(browse.branch ? String(browse.branch) : "");
  const [pickDate, setPickDate] = useState(browse.from.slice(0, 10));
  const [pickTime, setPickTime] = useState(browse.from.slice(11, 16));
  const [backDate, setBackDate] = useState(browse.to.slice(0, 10));
  const [backTime, setBackTime] = useState(browse.to.slice(11, 16));

  const hours = branches.find((b) => String(b.id) === branch)?.hours ?? allHours;
  const pickSlots = (date: string) => slotsFor(date, hours, { length: 30, step: 30, notBefore: date === now.date ? now.minutes + 60 : 0 });
  const backSlots = (date: string) => slotsFor(date, hours, { length: 0, step: 30 });
  const closed = (date: string) => pickSlots(date).length === 0;
  const closedBack = (date: string) => backSlots(date).length === 0;
  const pickOptions = pickSlots(pickDate);
  const backOptions = backSlots(backDate);
  const firstAfter = (slots: string[], wanted: string) => (slots.includes(wanted) ? wanted : (slots.find((s) => s >= "10:00") ?? slots[0] ?? ""));
  const time = firstAfter(pickOptions, pickTime);
  const timeBack = firstAfter(backOptions, backTime);
  const days = time && timeBack ? rentalDays(`${pickDate}T${time}`, `${backDate}T${timeBack}`) : 0;
  const ready = days >= 1 && !closed(pickDate) && !closedBack(backDate);

  const closedWeekdays = useMemo(() => {
    const fmt = new Intl.DateTimeFormat(locale === "ar" ? "ar-SY" : "en-GB", { weekday: "long", timeZone: "UTC" });
    return Array.from({ length: 7 }, (_, i) => addDays("2026-01-05", i)) // a Monday-to-Sunday week
      .filter((date) => !hours.some((row) => row.weekday === pythonWeekday(date)))
      .map((date) => fmt.format(new Date(`${date}T12:00:00Z`)));
  }, [hours, locale]);
  const note = closedWeekdays.length ? t("closedNote", { days: closedWeekdays.join(locale === "ar" ? " و" : ", ") }) : t("pastNote");

  const choosePickDate = (date: string) => {
    setPickDate(date);
    if (backDate <= date) {
      let back = addDays(date, 3);
      for (let i = 0; i < 7 && closedBack(back); i++) back = addDays(back, 1);
      setBackDate(back);
    }
  };

  const submit = () => {
    if (!ready) return;
    start(() =>
      router.push(rentBrowseHref(browse, { from: `${pickDate}T${time}`, to: `${backDate}T${timeBack}`, branch: branch ? Number(branch) : null, all: false }), {
        scroll: false,
      }),
    );
  };

  const timeItems = (slots: string[]) => slots.map((slot) => ({ value: slot, label: slot }));
  const calendar = { previous: t("previousMonth"), next: t("nextMonth") };

  return (
    <form
      className="grid grid-cols-[1.25fr_1fr] gap-3 rounded-2xl border border-glass-border bg-glass p-4 text-foreground shadow-xl backdrop-blur-xl sm:grid-cols-2 sm:p-5 lg:grid-cols-[1.2fr_1.15fr_0.8fr_1.15fr_0.8fr_auto] lg:items-end"
      onSubmit={(event) => {
        event.preventDefault();
        submit();
      }}
    >
      <FilterSelect
        className="col-span-2 lg:col-span-1"
        label={t("where")}
        value={branch}
        onChange={setBranch}
        anyLabel={t("anyBranch")}
        options={branches.map((b) => ({ value: String(b.id), label: b.label }))}
      />
      <DateField
        label={t("pickDate")}
        value={pickDate}
        onChange={choosePickDate}
        min={now.date}
        max={addDays(now.date, DAYS_AHEAD)}
        closed={closed}
        closedNote={note}
        locale={locale}
        labels={calendar}
      />
      <FilterSelect label={t("pickTime")} value={time} onChange={setPickTime} options={timeItems(pickOptions)} placeholder="—" disabled={!pickOptions.length} />
      <DateField
        label={t("backDate")}
        value={backDate}
        onChange={setBackDate}
        min={addDays(pickDate, 1)}
        max={addDays(pickDate, 90)}
        closed={closedBack}
        closedNote={note}
        locale={locale}
        labels={calendar}
      />
      <FilterSelect label={t("backTime")} value={timeBack} onChange={setBackTime} options={timeItems(backOptions)} placeholder="—" disabled={!backOptions.length} />
      <Button type="submit" variant="accent" size="lg" className="col-span-2 h-11 rounded-lg px-6 lg:col-span-1" disabled={!ready} loading={pending}>
        <Search aria-hidden />
        {ready ? t("search", { days }) : t("searchPlain")}
      </Button>
    </form>
  );
}
