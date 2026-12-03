"use client";

import { useTranslations } from "next-intl";
import { useTransition } from "react";

import { FilterSelect } from "@/components/ui/filter-select";
import { useRouter } from "@/i18n/navigation";
import { RENT_KINDS, type RentBrowse, type RentKind, rentBrowseHref } from "@/lib/rent-query";
import { cn } from "@/lib/utils";

/** Narrowing the results: kind of car, gearbox, price order - three dropdowns, applied as soon as one changes. */
export function RentFilters({ browse }: { browse: RentBrowse }) {
  const t = useTranslations("Rent.filters");
  const router = useRouter();
  const [pending, start] = useTransition();
  const go = (change: Partial<RentBrowse>) => start(() => router.push(rentBrowseHref(browse, change), { scroll: false }));

  return (
    <div className={cn("grid grid-cols-2 gap-3 sm:grid-cols-3 lg:max-w-3xl", pending && "opacity-60")} aria-busy={pending || undefined}>
      <FilterSelect
        label={t("kind")}
        value={browse.kind ?? ""}
        onChange={(value) => go({ kind: (value || null) as RentKind | null })}
        anyLabel={t("anyKind")}
        options={RENT_KINDS.map((kind) => ({ value: kind, label: t(`kinds.${kind}`) }))}
      />
      <FilterSelect
        label={t("gearbox")}
        value={browse.auto ? "auto" : ""}
        onChange={(value) => go({ auto: value === "auto" })}
        anyLabel={t("anyGearbox")}
        options={[{ value: "auto", label: t("automatic") }]}
      />
      <FilterSelect
        className="col-span-2 sm:col-span-1"
        label={t("order")}
        value={browse.sort}
        onChange={(value) => go({ sort: value === "price_desc" ? "price_desc" : "price" })}
        options={[
          { value: "price", label: t("cheapFirst") },
          { value: "price_desc", label: t("dearFirst") },
        ]}
      />
    </div>
  );
}
