"use client";

import { Search } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { type FormEvent, useId, useState } from "react";

import { Button } from "@/components/ui/button";
import { useRouter } from "@/i18n/navigation";
import type { Facets, Option } from "@/lib/public-api";
import { cn } from "@/lib/utils";

/** Round budget steps across the showroom's real price range. */
function budgetSteps(max: number | null) {
  if (!max) return [];
  const steps = [15000, 20000, 25000, 30000, 40000, 50000, 75000, 100000, 150000];
  const capped = steps.filter((step) => step < max);
  return [...capped, Math.ceil(max / 5000) * 5000];
}

const fieldClass =
  "h-12 w-full appearance-none rounded-[var(--radius-md)] border border-border bg-surface px-4 text-sm text-foreground transition-colors hover:border-border-strong focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring";

/**
 * A quick search over what the showroom really holds: buy or rent, make (only makes on display), body and a
 * budget built from the real price range. Opens the showroom (or rentals) with the filters in the URL.
 */
export function QuickSearch({ facets, bodyTypes }: { facets: Facets | null; bodyTypes: Option[] }) {
  const t = useTranslations("Home.search");
  const ar = useLocale() === "ar";
  const router = useRouter();
  const id = useId();
  const [mode, setMode] = useState<"buy" | "rent">("buy");
  const [make, setMake] = useState("");
  const [body, setBody] = useState("");
  const [budget, setBudget] = useState("");

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (mode === "rent") {
      router.push("/rent");
      return;
    }
    const query = new URLSearchParams();
    if (make) query.set("make_id", make);
    if (body) query.set("body_type", body);
    if (budget) query.set("price_max", budget);
    const search = query.toString();
    router.push(`/showroom${search ? `?${search}` : ""}`);
  };

  return (
    <section aria-labelledby={`${id}-title`} className="relative z-10 mx-auto max-w-6xl px-5 sm:px-8">
      <form
        onSubmit={submit}
        className="grid gap-4 rounded-[var(--radius-xl)] border border-border bg-surface p-5 shadow-lg sm:p-6 lg:grid-cols-[auto_1fr_1fr_1fr_auto] lg:items-end"
      >
        <div>
          <h2 id={`${id}-title`} className="mb-2 font-sans text-sm font-semibold">
            {t("title")}
          </h2>
          <div role="radiogroup" aria-label={t("mode")} className="inline-flex rounded-full bg-surface-2 p-1">
            {(["buy", "rent"] as const).map((value) => (
              <button
                key={value}
                type="button"
                role="radio"
                aria-checked={mode === value}
                onClick={() => setMode(value)}
                className={cn(
                  "h-10 rounded-full px-5 text-sm font-medium transition-colors",
                  mode === value ? "bg-primary text-on-primary shadow-sm" : "text-muted-foreground hover:text-foreground",
                )}
              >
                {t(value)}
              </button>
            ))}
          </div>
        </div>

        <label className="grid gap-2 text-sm font-medium">
          {t("make")}
          <select className={fieldClass} value={make} onChange={(e) => setMake(e.target.value)} disabled={mode === "rent"}>
            <option value="">{t("anyMake")}</option>
            {facets?.makes.map((m) => (
              <option key={m.id} value={m.id}>
                {ar ? m.name_ar : m.name_en}
              </option>
            ))}
          </select>
        </label>

        <label className="grid gap-2 text-sm font-medium">
          {t("body")}
          <select className={fieldClass} value={body} onChange={(e) => setBody(e.target.value)} disabled={mode === "rent"}>
            <option value="">{t("anyBody")}</option>
            {bodyTypes.map((option) => (
              <option key={option.value} value={option.value}>
                {ar ? option.ar : option.en}
              </option>
            ))}
          </select>
        </label>

        <label className="grid gap-2 text-sm font-medium">
          {t("budget")}
          <select className={fieldClass} value={budget} onChange={(e) => setBudget(e.target.value)} disabled={mode === "rent"}>
            <option value="">{t("anyBudget")}</option>
            {budgetSteps(facets?.price_max ?? null).map((step) => (
              <option key={step} value={step}>
                {t("upTo", { amount: step.toLocaleString(ar ? "ar-u-nu-latn" : "en") })}
              </option>
            ))}
          </select>
        </label>

        <Button type="submit" variant="accent" size="lg" className="h-12 px-8">
          <Search aria-hidden />
          {mode === "rent" ? t("seeRentals") : t("submit")}
        </Button>
      </form>
    </section>
  );
}
