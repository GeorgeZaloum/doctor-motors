"use client";

import { gsap } from "gsap";
import { ArrowUpRight } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useRef } from "react";

import { buttonVariants } from "@/components/ui/button";
import { Link } from "@/i18n/navigation";
import { cn } from "@/lib/utils";

import { useReducedMotion } from "./motion";

/** The scene behind the wall moves at this fraction of the scroll speed (the wall itself moves at 1). */
const SCENE_SPEED = 0.25;
const SCENE = "/scenes/night-road.jpg";

/**
 * "Holes in the wall": the section is a solid wall with three openings (an arch, a circle, a wide window) and one
 * shared scene behind them - a night road with light trails. Each opening clips its own copy of the scene, and
 * every copy is fixed to the screen and shifted by the same amount, so the openings look onto one continuous
 * landscape that drifts at a quarter of the scroll speed while the wall and its text scroll normally.
 * (Works because `clip-path` also clips `position: fixed` children; no ancestor of an opening may be transformed.)
 * Reduced motion: the scene simply fills each opening and does not move.
 */
export function RoadWindows() {
  const t = useTranslations("Home.road");
  const reduced = useReducedMotion();
  const root = useRef<HTMLElement>(null);

  useEffect(() => {
    const section = root.current;
    if (!section || reduced) return;
    // Read straight from the section's live position each frame (on GSAP's ticker, the same frame as Lenis), so
    // layout changes above it - the hero growing to its tour height, offers loading - can never leave it stale.
    let visible = false;
    let last = "";
    const tick = () => {
      if (!visible) return;
      const rect = section.getBoundingClientRect();
      const span = rect.height + window.innerHeight;
      const progress = Math.min(1, Math.max(0, (window.innerHeight - rect.top) / span));
      // How far the scene travels while the section crosses the screen; the scene is that much taller than the screen.
      const reach = SCENE_SPEED * span;
      const next = `${reach.toFixed(1)}|${progress.toFixed(4)}`;
      if (next === last) return;
      last = next;
      section.style.setProperty("--reach", `${reach}px`);
      section.style.setProperty("--shift", `${(0.5 - progress) * reach}px`);
      section.style.setProperty("--zoom", String(1.12 - progress * 0.12));
    };
    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      tick();
    });
    observer.observe(section);
    gsap.ticker.add(tick);
    return () => {
      observer.disconnect();
      gsap.ticker.remove(tick);
    };
  }, [reduced]);

  const scene = <Scene still={reduced} />;
  const facts = ["route", "drive", "price"] as const;

  return (
    <section ref={root} aria-labelledby="road-title" className="road-wall relative bg-background py-24 sm:py-32">
      <div className="mx-auto grid max-w-7xl gap-10 px-5 sm:px-8 lg:grid-cols-12 lg:gap-12">
        {/* The arch */}
        <Opening radius="999px 999px 2rem 2rem" className="h-[62vh] min-h-[420px] lg:col-span-7 lg:h-[82vh]">{scene}</Opening>

        <div className="flex flex-col justify-center lg:col-span-5">
          <p className="text-sm font-semibold tracking-wide text-accent-text">{t("eyebrow")}</p>
          <h2 id="road-title" className="mt-3 text-4xl font-semibold leading-tight sm:text-5xl">
            {t("title")}
          </h2>
          <p className="mt-5 leading-8 text-muted-foreground">{t("body")}</p>
          <div className="mt-8 flex items-center gap-6">
            {/* The circle */}
            <Opening radius="50%" className="size-32 shrink-0 sm:size-40">{scene}</Opening>
            <p className="text-sm leading-7 text-muted-foreground">{t("circle")}</p>
          </div>
        </div>

        <dl className="grid gap-8 self-center sm:grid-cols-3 lg:col-span-4 lg:grid-cols-1">
          {facts.map((key) => (
            <div key={key} className="border-s-2 border-accent ps-5">
              <dt className="text-sm text-muted-foreground">{t(`facts.${key}.label`)}</dt>
              <dd className="mt-1 font-display text-4xl font-semibold">{t(`facts.${key}.value`)}</dd>
            </div>
          ))}
        </dl>

        {/* The wide window */}
        <div className="lg:col-span-8">
          <Opening radius="2rem" className="h-[44vh] min-h-[300px]">
            {scene}
            <div className="absolute inset-x-0 bottom-0 flex flex-wrap items-end justify-between gap-4 bg-gradient-to-t from-black/70 to-transparent p-6 text-white sm:p-8">
              <p className="max-w-md font-display text-2xl font-semibold sm:text-3xl">{t("window")}</p>
              <Link href="/showroom" className={buttonVariants({ variant: "accent", size: "lg", className: "px-7" })}>
                {t("cta")}
                <ArrowUpRight aria-hidden className="rtl:-scale-x-100" />
              </Link>
            </div>
          </Opening>
        </div>
      </div>
    </section>
  );
}

/**
 * An opening in the wall: clips the scene (clip-path, because overflow does not clip fixed children), with a dark
 * inner edge so the wall reads as thick.
 */
function Opening({ className, radius, children }: { className?: string; radius: string; children: React.ReactNode }) {
  return (
    <div className={cn("relative bg-black", className)} style={{ borderRadius: radius, clipPath: `inset(0 round ${radius})` }}>
      {children}
      <div aria-hidden className="road-opening-edge pointer-events-none absolute inset-0 rounded-[inherit]" />
    </div>
  );
}

function Scene({ still }: { still: boolean }) {
  return (
    <div
      aria-hidden
      className={still ? "absolute inset-0 bg-cover bg-center" : "road-scene"}
      style={{ backgroundImage: `url(${SCENE})` }}
    />
  );
}
