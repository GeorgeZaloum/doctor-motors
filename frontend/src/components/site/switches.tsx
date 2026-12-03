"use client";

import { Languages } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useSyncExternalStore } from "react";

import { buttonVariants } from "@/components/ui/button";
import { usePathname } from "@/i18n/navigation";
import { useThemeSwitch } from "@/lib/theme/use-theme-switch";
import { cn } from "@/lib/utils";

import { HeadlightIcon } from "./headlight-icon";

const subscribeNoop = () => () => {};

/**
 * Switches language with a full page load: the root layout owns `lang` and `dir`, and a client transition
 * would re-mount next-themes' script (the lease project hit that React error).
 */
export function LocaleSwitch({ className }: { className?: string }) {
  const t = useTranslations("Locale");
  const locale = useLocale();
  const pathname = usePathname();
  const other = locale === "ar" ? "en" : "ar";
  return (
    <a
      href={`/${other}${pathname === "/" ? "" : pathname}`}
      hrefLang={other}
      lang={other}
      // Keep the query (filters, an emailed link's token) without useSearchParams, which would make static pages bail out.
      onClick={(event) => {
        if (window.location.search) event.currentTarget.search = window.location.search;
      }}
      className={cn(buttonVariants({ variant: "ghost", size: "sm" }), "gap-1.5 px-3", className)}
    >
      <Languages aria-hidden />
      {t("switchTo")}
    </a>
  );
}

/** Day ⇄ night. The headlamp's beams light up at night - and so does the 3D car on the landing page. */
export function ThemeToggle({ withLabel = false }: { withLabel?: boolean }) {
  const t = useTranslations("Theme");
  const { resolvedTheme, switchTheme } = useThemeSwitch();
  const mounted = useSyncExternalStore(subscribeNoop, () => true, () => false);
  const night = mounted && resolvedTheme === "dark";
  const label = night ? t("toggleToLight") : t("toggleToDark");

  return (
    <button
      type="button"
      onClick={() => switchTheme(night ? "light" : "dark")}
      aria-label={withLabel ? undefined : label}
      aria-pressed={mounted ? night : undefined}
      title={label}
      className={cn(
        buttonVariants({ variant: "ghost", size: withLabel ? "md" : "icon" }),
        "rounded-full",
        night && "text-accent-text",
      )}
    >
      <HeadlightIcon />
      {withLabel && <span>{night ? t("dark") : t("light")}</span>}
    </button>
  );
}
