"use client";

import { ChevronDown, RotateCcw, Search, SlidersHorizontal } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { type FormEvent, useEffect, useState, useTransition } from "react";

import { FilterSelect, type SelectOption } from "@/components/ui/filter-select";
import { useRouter } from "@/i18n/navigation";
import type { Branch, CarModel, Facets, Option } from "@/lib/public-api";
import { type FilterKey, type ShowroomQuery, SORTS, showroomHref } from "@/lib/showroom-query";
import { cn } from "@/lib/utils";

const FOLD_KEY = "dm.showroom.filters";

type Change = Partial<Record<FilterKey | "sort" | "page", string | null>>;

interface Props {
  query: ShowroomQuery;
  facets: Facets | null;
  models: CarModel[];
  branches: Branch[];
  options: { body_types: Option[]; fuel_types: Option[]; transmissions: Option[]; conditions: Option[] };
  /** The result count, shown at the foot of the card. */
  count: number | null;
}

const PRICES = [5000, 10000, 15000, 20000, 25000, 30000, 40000, 50000, 60000, 75000, 100000];
const MILEAGES = [20000, 40000, 60000, 80000, 100000, 150000, 200000];
const SCORES = [95, 90, 80, 70];
/** What a dealer of passenger cars stocks (no buses, trucks or hydrogen in the lists). */
const BODIES = ["sedan", "hatchback", "suv", "crossover", "coupe", "convertible", "wagon", "pickup", "van", "minivan"];
const FUELS = ["petrol", "diesel", "hybrid", "mild_hybrid", "plug_in_hybrid", "electric"];

/**
 * All the showroom's filters in one card, as labelled dropdowns in a grid (the layout used by the large car
 * marketplaces): search and order, make and model, body, fuel, price and year from/to, gearbox, mileage,
 * condition, Doctor score, branch. A change applies at once and lives in the URL. On phones the card folds
 * behind one button and opens in place.
 */
export function Filters({ query, facets, models, branches, options, count }: Props) {
  const t = useTranslations("Showroom.filters");
  const ts = useTranslations("Showroom.sort");
  const ar = useLocale() === "ar";
  const router = useRouter();
  const [pending, start] = useTransition();
  // null = not chosen yet: open on tablets and computers, folded on phones (CSS decides, so no flash).
  // A choice is remembered for the next visit.
  const [open, setOpen] = useState<boolean | null>(null);
  useEffect(() => {
    const saved = window.localStorage.getItem(FOLD_KEY);
    // eslint-disable-next-line react-hooks/set-state-in-effect -- read once from storage after hydration
    if (saved === "open" || saved === "closed") setOpen(saved === "open");
  }, []);
  const toggle = () => {
    const visible = open ?? window.matchMedia("(min-width: 768px)").matches;
    setOpen(!visible);
    window.localStorage.setItem(FOLD_KEY, visible ? "closed" : "open");
  };
  const f = query.filters;
  const apply = (change: Change) => start(() => router.push(showroomHref(query, change), { scroll: false }));
  const set = (key: FilterKey) => (value: string) => apply({ [key]: value || null });
  const active = Object.keys(f).length;

  const name = (o: { name_ar: string; name_en: string }) => (ar ? o.name_ar : o.name_en);
  const vocab = (all: Option[], keep?: string[]): SelectOption[] =>
    (keep ? keep.map((v) => all.find((o) => o.value === v)).filter((o): o is Option => !!o) : all).map((o) => ({ value: o.value, label: ar ? o.ar : o.en }));
  const number = (n: number) => n.toLocaleString(ar ? "ar-SY-u-nu-latn" : "en-US");
  const money = (n: number) => `$${number(n)}`;
  const latest = facets?.year_max ?? 2026;
  const years = Array.from({ length: 17 }, (_, i) => String(latest - i));

  return (
    <section aria-label={t("title")} className="rounded-2xl border border-border bg-surface shadow-sm">
      <button
        type="button"
        className="group flex w-full items-center justify-between gap-3 px-5 py-4 text-start"
        aria-expanded={open ?? undefined}
        aria-controls="showroom-filters"
        onClick={toggle}
      >
        <span className="flex items-center gap-2 font-semibold">
          <SlidersHorizontal aria-hidden className="size-4 text-accent-text" />
          {t("title")}
          {active > 0 && <span className="grid size-5 place-items-center rounded-full bg-accent text-[11px] text-on-accent">{active}</span>}
        </span>
        <span className="inline-flex items-center gap-1.5 text-sm text-muted-foreground group-hover:text-foreground">
          <span className={cn(open === null && "md:hidden")}>{open ? t("hide") : t("showAll")}</span>
          {open === null ? <span className="hidden md:inline">{t("hide")}</span> : null}
          <ChevronDown
            aria-hidden
            className={cn("size-4 transition-transform duration-200", open ? "rotate-180" : open === null ? "md:rotate-180" : "")}
          />
        </span>
      </button>

      <div
        id="showroom-filters"
        className={cn(
          "gap-5 border-t border-border p-5",
          open === null ? "hidden md:grid" : open ? "grid" : "hidden",
          pending && "opacity-60",
        )}
        aria-busy={pending || undefined}
      >
        <div className="grid grid-cols-2 gap-3 md:grid-cols-[1fr_auto_auto]">
          <SearchBox key={f.search ?? ""} initial={f.search ?? ""} onSearch={(value) => apply({ search: value || null })} />
          <FilterSelect
            className="md:w-56"
            label={t("branch")}
            value={f.branch_id ?? ""}
            onChange={set("branch_id")}
            anyLabel={t("anyBranch")}
            options={branches
              .filter((b) => b.offers_sales !== false)
              .map((b) => ({ value: String(b.id), label: ar ? `${b.city_ar} · ${b.name_ar}` : `${b.city_en} · ${b.name_en}` }))}
          />
          <FilterSelect className="md:w-52" label={ts("label")} value={query.sort} onChange={(value) => apply({ sort: value })} options={SORTS.map((sort) => ({ value: sort, label: ts(sort) }))} />
        </div>

        <div className="grid grid-cols-2 gap-x-3 gap-y-4 md:grid-cols-3 lg:grid-cols-4">
          <FilterSelect
            label={t("make")}
            value={f.make_id ?? ""}
            onChange={set("make_id")}
            anyLabel={t("allMakes")}
            options={(facets?.makes ?? []).map((m) => ({ value: String(m.id), label: name(m) }))}
          />
          <FilterSelect
            label={t("model")}
            value={f.model_id ?? ""}
            onChange={set("model_id")}
            anyLabel={f.make_id ? t("allModels") : t("pickMake")}
            options={models.map((m) => ({ value: String(m.id), label: name(m) }))}
            disabled={!f.make_id}
          />
          <FilterSelect label={t("body")} value={f.body_type ?? ""} onChange={set("body_type")} anyLabel={t("any")} options={vocab(options.body_types, BODIES)} />
          <FilterSelect label={t("fuel")} value={f.fuel_type ?? ""} onChange={set("fuel_type")} anyLabel={t("any")} options={vocab(options.fuel_types, FUELS)} />
          <FilterSelect
            label={t("priceFrom")}
            value={f.price_min ?? ""}
            onChange={set("price_min")}
            anyLabel={t("noMin")}
            options={PRICES.filter((p) => !f.price_max || p < Number(f.price_max)).map((p) => ({ value: String(p), label: money(p) }))}
          />
          <FilterSelect
            label={t("priceTo")}
            value={f.price_max ?? ""}
            onChange={set("price_max")}
            anyLabel={t("noMax")}
            options={PRICES.filter((p) => !f.price_min || p > Number(f.price_min)).map((p) => ({ value: String(p), label: money(p) }))}
          />
          <FilterSelect
            label={t("yearFrom")}
            value={f.year_min ?? ""}
            onChange={set("year_min")}
            anyLabel={t("noMin")}
            options={years.filter((y) => !f.year_max || y <= f.year_max).map((y) => ({ value: y, label: y }))}
          />
          <FilterSelect
            label={t("yearTo")}
            value={f.year_max ?? ""}
            onChange={set("year_max")}
            anyLabel={t("noMax")}
            options={years.filter((y) => !f.year_min || y >= f.year_min).map((y) => ({ value: y, label: y }))}
          />
          <FilterSelect label={t("transmission")} value={f.transmission ?? ""} onChange={set("transmission")} anyLabel={t("any")} options={vocab(options.transmissions)} />
          <FilterSelect
            label={t("mileageMax")}
            value={f.mileage_max ?? ""}
            onChange={set("mileage_max")}
            anyLabel={t("any")}
            options={MILEAGES.map((km) => ({ value: String(km), label: t("kmUpTo", { km: number(km) }) }))}
          />
          <FilterSelect label={t("condition")} value={f.condition ?? ""} onChange={set("condition")} anyLabel={t("any")} options={vocab(options.conditions)} />
          <FilterSelect
            label={t("score")}
            value={f.score_min ?? ""}
            onChange={set("score_min")}
            anyLabel={t("any")}
            options={SCORES.map((score) => ({ value: String(score), label: t("scoreAtLeast", { score }) }))}
          />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-4">
          <p className="text-sm text-muted-foreground" aria-live="polite">
            {count == null ? "" : t("found", { count })}
          </p>
          {active > 0 ? (
            <button
              type="button"
              onClick={() => start(() => router.push(showroomHref({ ...query, filters: {} }), { scroll: false }))}
              className="inline-flex items-center gap-1.5 text-sm font-medium text-accent-text hover:underline"
            >
              <RotateCcw aria-hidden className="size-4" />
              {t("clear")}
            </button>
          ) : null}
        </div>
      </div>
    </section>
  );
}

function SearchBox({ initial, onSearch }: { initial: string; onSearch: (value: string) => void }) {
  const t = useTranslations("Showroom.filters");
  const [value, setValue] = useState(initial);
  const submit = (event: FormEvent) => {
    event.preventDefault();
    onSearch(value.trim());
  };
  return (
    <form role="search" onSubmit={submit} className="col-span-2 grid gap-1.5 md:col-span-1">
      <label htmlFor="showroom-search" className="text-xs font-semibold text-muted-foreground">
        {t("searchLabel")}
      </label>
      <div className="relative">
        <Search aria-hidden className="pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
        <input
          id="showroom-search"
          type="search"
          placeholder={t("search")}
          maxLength={60}
          className="h-11 w-full rounded-lg border border-border-strong bg-background/60 ps-10 pe-24 text-sm shadow-sm transition-colors focus-visible:border-ring focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-ring/25"
          value={value}
          onChange={(e) => setValue(e.target.value)}
        />
        <button type="submit" className="absolute inset-y-1 end-1 rounded-md bg-accent px-4 text-sm font-semibold text-on-accent transition-colors hover:bg-accent-hover">
          {t("searchGo")}
        </button>
      </div>
    </form>
  );
}
