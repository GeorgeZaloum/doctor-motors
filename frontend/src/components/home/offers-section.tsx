"use client";

import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { ArrowUpRight } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useRef } from "react";

import { buttonVariants } from "@/components/ui/button";
import { Link } from "@/i18n/navigation";
import type { ShowcaseEntry } from "@/lib/public-api";
import { cn } from "@/lib/utils";

import { useReducedMotion, useTouring } from "./motion";
import { OfferCard } from "./offer-card";

/** How far each card drifts against the scroll (two-layer parallax: the backdrop drifts the other way). */
const DEPTH = [0, 0.6, 1, 0.4, 0.9, 0.5];

/**
 * The six offers the management picked (storefront showcase), in their places: the first is the large featured
 * card. Two parallax layers: a slow backdrop (giant wordmark + rosso glow) and the cards, which drift at slightly
 * different speeds by column; cards rise in as they enter. When the 3D hero ran, its smoke already revealed this
 * section's heading, so the heading here stays for screen readers only.
 */
export function OffersSection({ entries }: { entries: ShowcaseEntry[] }) {
  const t = useTranslations("Home");
  const touring = useTouring();
  const reduced = useReducedMotion();
  const root = useRef<HTMLElement>(null);

  useEffect(() => {
    const section = root.current;
    if (!section || reduced) return;
    gsap.registerPlugin(ScrollTrigger);
    const context = gsap.context(() => {
      gsap.fromTo(
        "[data-backdrop]",
        { yPercent: -30 },
        { yPercent: 40, ease: "none", scrollTrigger: { trigger: section, start: "top bottom", end: "bottom top", scrub: true } },
      );
      gsap.utils.toArray<HTMLElement>("[data-depth]").forEach((card) => {
        const depth = Number(card.dataset.depth);
        gsap.fromTo(
          card,
          { y: 130 * depth },
          { y: -130 * depth, ease: "none", scrollTrigger: { trigger: section, start: "top bottom", end: "bottom top", scrub: true } },
        );
      });
      ScrollTrigger.batch("[data-rise]", {
        start: "top 88%",
        once: true,
        onEnter: (batch) =>
          gsap.fromTo(batch, { autoAlpha: 0, y: 48 }, { autoAlpha: 1, y: 0, duration: 1, ease: "expo.out", stagger: 0.09 }),
      });
    }, section);
    return () => context.revert();
  }, [reduced, entries.length]);

  return (
    <section
      ref={root}
      aria-labelledby="offers-title"
      className={cn("relative isolate overflow-hidden bg-background pb-24", touring ? "pt-10" : "pt-24")}
    >
      <div aria-hidden data-backdrop className="pointer-events-none absolute inset-x-0 top-0 -z-10 h-[120%]">
        <div className="offers-glow absolute inset-0" />
        <p className="absolute inset-x-0 top-[18%] select-none whitespace-nowrap text-center font-display text-[clamp(5rem,18vw,16rem)] font-bold leading-none text-foreground/[0.07]">
          {t("offers.backdrop")}
        </p>
      </div>

      <div className="mx-auto max-w-7xl px-5 sm:px-8">
        <header className={cn("mx-auto mb-12 max-w-2xl text-center", touring && "sr-only")}>
          <p className="text-sm font-semibold tracking-wide text-accent-text">{t("reveal.eyebrow")}</p>
          <h2 id="offers-title" className="mt-3 text-4xl font-semibold sm:text-5xl">
            {t("reveal.title")}
          </h2>
          <p className="mt-4 text-muted-foreground">{t("reveal.body")}</p>
        </header>

        {entries.length === 0 ? (
          <div className="mx-auto max-w-md rounded-[var(--radius-xl)] border border-border bg-surface p-8 text-center">
            <p className="text-lg font-semibold">{t("offers.emptyTitle")}</p>
            <p className="mt-2 text-sm text-muted-foreground">{t("offers.emptyBody")}</p>
            <Link href="/showroom" className={buttonVariants({ variant: "accent", className: "mt-6 px-6" })}>
              {t("offers.viewAll")}
            </Link>
          </div>
        ) : (
          <ul className="grid gap-6 md:grid-cols-3">
            {entries.map((entry, index) => (
              <li
                key={entry.position}
                data-depth={DEPTH[index % DEPTH.length]}
                className={cn(index === 0 && "md:col-span-2 md:row-span-2")}
              >
                <div data-rise className="h-full">
                  <OfferCard entry={entry} featured={index === 0} priority={index === 0} />
                </div>
              </li>
            ))}
          </ul>
        )}

        {entries.length > 0 && (
          <div className="mt-12 text-center">
            <Link href="/offers" className={buttonVariants({ variant: "outline", size: "lg", className: "px-7" })}>
              {t("offers.viewAll")}
              <ArrowUpRight aria-hidden className="rtl:-scale-x-100" />
            </Link>
          </div>
        )}
      </div>
    </section>
  );
}
