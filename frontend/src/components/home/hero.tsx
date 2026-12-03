"use client";

import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { ChevronDown } from "lucide-react";
import dynamic from "next/dynamic";
import { useTranslations } from "next-intl";
import { type ReactNode, useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";

import { PHASES, revealed } from "@/components/three/drive";
import { PAINTS, type PaintName } from "@/components/three/palette";
import { paintStore, stageShownAt, tourStore, usePaint, useTour, useTourValue } from "@/components/three/stores";
import { cn } from "@/lib/utils";

import { useReducedMotion, useWebGL } from "./motion";

/**
 * The engine sound is frozen for now (the user found it unpleasant). The code stays in sound-toggle.tsx and
 * lib/sound/engine.ts; set this to true to bring the button back.
 */
const SOUND_ENABLED = false;
const SoundToggle = dynamic(() => import("./sound-toggle").then((m) => m.SoundToggle), { ssr: false });

const isRevealed = (p: number) => revealed(p);
const showsPicker = (p: number) => p < PHASES.tourEnd - 0.04;

const Studio = dynamic(() => import("@/components/three/studio").then((m) => m.Studio), { ssr: false });
const SmokeVeil = dynamic(() => import("@/components/three/smoke-veil").then((m) => m.SmokeVeil), { ssr: false });

/**
 * The camera stops of the tour that carry a caption (matching STOPS in studio.tsx). `side` is the half of the
 * screen the car leaves empty at that stop - a physical side, since the 3D scene is not mirrored in Arabic - and
 * `top` lifts the chapter above the car where both sides are taken.
 */
const CAPTIONS = [
  { at: 0.12, key: "check", side: "right", top: false },
  { at: 0.26, key: "trade", side: "left", top: false },
  { at: 0.41, key: "launch", side: "right", top: true }, // side profile + burnout dust: only the sky is free
] as const;
/** How far (in scroll progress) a caption stays visible either side of its stop. */
const CAPTION_SPAN = 0.065;

/**
 * The landing hero. The 3D showroom stays pinned while the visitor scrolls: a walk-around (face, rear
 * three-quarter), then the launch - burnout, take-off, a dust plume - and the smoke rolls over the screen. At its
 * peak the 3D stage is swapped for the start of the next section, which the thinning smoke reveals (timeline in
 * components/three/drive.ts). Before the car loads - and without WebGL - a matching backdrop stands in.
 * Reduced motion: no tour, no launch, a parked car, a normal-height hero.
 */
export function Hero({ children }: { children: ReactNode }) {
  const webgl = useWebGL();
  const still = useReducedMotion();
  const tour = useRef<HTMLDivElement>(null);
  const touring = webgl && !still;
  // Only these flags re-render the hero; the per-frame values are read by the small layers below.
  const swapped = useTourValue(isRevealed) && touring;
  const pickerShown = useTourValue(showsPicker);
  const stage = useStage(webgl);
  // The tour height is in the server's HTML: growing the page from 1 to 5.6 screens after hydration was one big
  // layout shift (Lighthouse CLS 1.0). Reduced motion drops it in CSS before any script runs; only a browser
  // found to have no WebGL shrinks it afterwards.
  const hydrated = useSyncExternalStore(noSubscribe, () => true, () => false);
  const tall = touring || !hydrated;

  useEffect(() => {
    if (!touring || !tour.current) return;
    gsap.registerPlugin(ScrollTrigger);
    const trigger = ScrollTrigger.create({
      trigger: tour.current,
      start: "top top",
      end: "bottom bottom",
      scrub: 0.8,
      onUpdate: (self) => tourStore.set(self.progress),
    });
    // The hero just grew to its tour height: every trigger created below it measured a shorter page.
    ScrollTrigger.refresh();
    return () => {
      trigger.kill();
      tourStore.set(0);
    };
  }, [touring]);

  return (
    <div ref={tour} className={cn("relative", tall && "h-[560vh] motion-reduce:h-auto")}>
      <section className="sticky top-0 isolate h-dvh min-h-[640px] overflow-hidden">
        <div aria-hidden className="hero-backdrop absolute inset-0 -z-10" />
        {touring && <RevealLayer shown={swapped} />}
        {/* The poster is the hero until the live stage is ready, and the hero itself without WebGL. */}
        <HeroPoster hidden={stage.shown} />
        {stage.mount && (
          <div
            aria-hidden
            className={cn(
              "absolute inset-0 -z-10",
              swapped ? "invisible" : "transition-opacity duration-[1400ms] ease-[var(--ease-lux)]",
              stage.shown ? "opacity-100" : "opacity-0",
            )}
          >
            <Studio still={still} capture={stage.capture} onReady={stage.onReady} />
          </div>
        )}
        <div aria-hidden className="hero-glass absolute inset-0 -z-10" />
        <HeadlineLayer touring={touring}>{children}</HeadlineLayer>
        {stage.shown && pickerShown && <PaintPicker />}
        {SOUND_ENABLED && touring && stage.shown && !swapped && <SoundToggle className="absolute bottom-6 start-5 sm:start-8" />}
        {touring && stage.mount && <SmokeVeil />}
        {/* Above the smoke: the last chapter plays while the burnout dust rises behind it. */}
        {touring && <Captions />}
      </section>
    </div>
  );
}

const noSubscribe = () => () => {};
const isPosterCapture = () => process.env.NODE_ENV !== "production" && new URLSearchParams(window.location.search).has("poster");

/** How long the glass intro runs before the stage may cross-fade in (matches .hero-glass in globals.css). */
const INTRO_MS = 1300;

/**
 * The live stage's life cycle. It mounts after the first paint (when the browser is idle), so the headline,
 * the poster and the glass intro show at once; it stays invisible while it loads and warms up, and takes over
 * only when it reports ready AND the glass intro has played - never a half-built frame on screen.
 */
function useStage(webgl: boolean) {
  const [mount, setMount] = useState(false);
  const [ready, setReady] = useState(false);
  const [introDone, setIntroDone] = useState(false);
  // Dev tool: /?poster=1 renders and saves the poster images (see PosterCapture).
  const capture = useSyncExternalStore(noSubscribe, isPosterCapture, () => false);
  const shown = mount && ready && introDone;

  useEffect(() => {
    const intro = window.setTimeout(() => setIntroDone(true), INTRO_MS);
    if (!webgl) return () => window.clearTimeout(intro);
    const idle = window.requestIdleCallback
      ? window.requestIdleCallback(() => setMount(true), { timeout: 700 })
      : window.setTimeout(() => setMount(true), 200);
    return () => {
      window.clearTimeout(intro);
      if (window.cancelIdleCallback) window.cancelIdleCallback(idle);
      else window.clearTimeout(idle);
    };
  }, [webgl]);

  useEffect(() => {
    stageShownAt.set(shown ? performance.now() : null);
  }, [shown]);

  const onReady = useCallback(() => setReady(true), []);
  return { mount, shown, capture, onReady };
}

/**
 * The car as a still image, rendered from the same 3D scene and pose (public/posters, made with /?poster=1):
 * landscape or portrait framing, day or night paint. It fades out under the live stage once that takes over.
 */
function HeroPoster({ hidden }: { hidden: boolean }) {
  const [failed, setFailed] = useState(false);
  if (failed) return null;
  const variant = (theme: "day" | "night") => (
    <picture className={cn("hero-poster", theme === "day" ? "hero-poster-day" : "hero-poster-night")}>
      <source media="(orientation: portrait)" srcSet={`/posters/hero-portrait-${theme}.webp`} />
      <img
        src={`/posters/hero-landscape-${theme}.webp`}
        alt=""
        decoding="async"
        fetchPriority="high"
        onError={() => setFailed(true)}
        className="size-full object-cover"
      />
    </picture>
  );
  return (
    <div
      aria-hidden
      className={cn("absolute inset-0 -z-10 transition-opacity duration-700", hidden ? "opacity-0 delay-[1400ms]" : "opacity-100")}
    >
      {variant("day")}
      {variant("night")}
    </div>
  );
}

/** The headline fades and rises away as the tour begins. */
function HeadlineLayer({ children, touring }: { children: ReactNode; touring: boolean }) {
  const progress = useTour();
  const t = useTranslations("Home");
  const fade = touring ? Math.max(0, 1 - progress / 0.05) : 1;
  return (
    <>
      <div
        className="h-full"
        style={{ opacity: fade, transform: `translateY(${(1 - fade) * -40}px)`, visibility: fade === 0 ? "hidden" : undefined }}
      >
        {children}
      </div>
      {touring && (
        <p
          aria-hidden
          className="pointer-events-none absolute inset-x-0 bottom-24 flex flex-col items-center gap-1 text-xs tracking-wide text-muted-foreground sm:bottom-8"
          style={{ opacity: fade }}
        >
          {t("scrollHint")}
          <ChevronDown className="size-4 animate-bounce" />
        </p>
      )}
    </>
  );
}

/**
 * The tour's chapters - set like a car maker's film titles, not as boxes: a thin outlined chapter number, a
 * hairline drawn by the scroll, and a title that rises out of a mask line by line, all on a soft shadow that
 * keeps them legible over the car without a panel. A rail at the edge shows the three chapters and where the
 * visitor is. Everything follows the scroll (no timers), so scrolling back plays it in reverse.
 */
function Captions() {
  const t = useTranslations("Home.tour");
  const progress = useTour();
  const first = CAPTIONS[0].at - CAPTION_SPAN;
  const last = CAPTIONS[CAPTIONS.length - 1].at + CAPTION_SPAN;
  const railShown = clamp01(Math.min((progress - first + 0.02) / 0.03, (last + 0.02 - progress) / 0.03));
  return (
    // Decorative: the sections below carry the same content as real headings for screen readers.
    <div aria-hidden className="pointer-events-none absolute inset-0">
      {CAPTIONS.map(({ at, key, side, top }, index) => {
        const local = (progress - (at - CAPTION_SPAN)) / (2 * CAPTION_SPAN); // 0 → 1 across this chapter
        if (local <= 0 || local >= 1) return null;
        const step = (delay: number) => {
          const rise = smooth(clamp01((local - delay) / 0.3));
          const fall = smooth(clamp01((local - 0.7 - delay * 0.4) / 0.3));
          return clamp01(rise - fall);
        };
        const number = step(0);
        const rule = step(0.04);
        const title = step(0.08);
        const body = step(0.14);
        return (
          <div
            key={key}
            data-side={side}
            data-top={top || undefined}
            className={cn(
              "tour-chapter absolute inset-y-0 flex w-full items-start px-6 pt-24 sm:w-[34rem] sm:px-12 sm:pt-0 lg:px-16",
              top ? "sm:items-start sm:pt-14" : "sm:items-center",
            )}
            // A physical side on purpose (the car is not mirrored in RTL), hence a style, not a logical class.
            style={side === "right" ? { right: 0 } : { left: 0 }}
          >
            <div className="relative">
              <span
                className="tour-chapter-number block font-display text-[3.25rem] leading-none font-semibold tabular-nums sm:text-[7rem] 2xl:text-[8.5rem]"
                style={{ opacity: number * 0.9, transform: `translateY(${(1 - number) * 30}px)` }}
              >
                {String(index + 1).padStart(2, "0")}
              </span>
              <div className="mt-4 flex items-center gap-4">
                <span className="h-px w-16 origin-[var(--rule-origin)] bg-accent-text sm:w-24" style={{ transform: `scaleX(${rule})` }} />
                <span className="text-[0.7rem] font-semibold tracking-[0.28em] text-accent-text uppercase" style={{ opacity: rule }}>
                  {t(`${key}.eyebrow`)}
                </span>
              </div>
              <p className="mt-5 overflow-hidden pb-1 font-display text-4xl leading-[1.15] font-semibold text-balance text-foreground sm:text-5xl 2xl:text-6xl">
                <span className="block" style={{ transform: `translateY(${(1 - title) * 110}%)`, opacity: Math.min(1, title * 1.6) }}>
                  {t(`${key}.title`)}
                </span>
              </p>
              <p
                className="mt-4 max-w-md text-base leading-7 text-muted-foreground sm:text-lg sm:leading-8"
                style={{ opacity: body, transform: `translateY(${(1 - body) * 14}px)` }}
              >
                {t(`${key}.body`)}
              </p>
            </div>
          </div>
        );
      })}
      <ol
        className="absolute inset-x-0 bottom-8 mx-auto hidden w-fit items-center gap-4 sm:flex"
        style={{ opacity: railShown }}
      >
        {CAPTIONS.map(({ at, key }, index) => {
          const active = Math.abs(progress - at) <= CAPTION_SPAN;
          const done = progress > at + CAPTION_SPAN;
          const fill = clamp01((progress - (at - CAPTION_SPAN)) / (2 * CAPTION_SPAN));
          return (
            <li key={key} className="flex items-center gap-3">
              <span
                className={cn(
                  "text-[0.7rem] tracking-[0.2em] tabular-nums transition-colors duration-500",
                  active ? "text-foreground" : "text-muted-foreground/70",
                )}
              >
                {String(index + 1).padStart(2, "0")}
              </span>
              <span className="relative h-px w-14 overflow-hidden bg-border-strong">
                <span
                  className="absolute inset-y-0 start-0 bg-accent-text"
                  style={{ width: `${(done ? 1 : active ? fill : 0) * 100}%` }}
                />
              </span>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

const smooth = (v: number) => v * v * (3 - 2 * v);
const clamp01 = (v: number) => Math.min(1, Math.max(0, v));

const PAINT_ORDER: PaintName[] = ["rosso", "pearl", "graphite", "midnight"];

/** Four luxury paints; the car starts in rosso (the brand colour) in both themes. */
function PaintPicker() {
  const t = useTranslations("Home.paint");
  const picked = usePaint();
  return (
    <div
      role="radiogroup"
      aria-label={t("label")}
      className="absolute bottom-6 end-5 flex items-center gap-1.5 rounded-full border border-glass-border bg-glass p-1.5 shadow-md backdrop-blur-xl sm:end-8"
    >
      {PAINT_ORDER.map((name) => (
        <button
          key={name}
          type="button"
          role="radio"
          aria-checked={picked === name}
          aria-label={t(name)}
          title={t(name)}
          onClick={() => paintStore.set(name)}
          className="grid size-9 place-items-center rounded-full transition-transform hover:scale-110 aria-checked:ring-2 aria-checked:ring-ring aria-checked:ring-offset-2 aria-checked:ring-offset-surface pointer-coarse:size-11"
        >
          <span
            aria-hidden
            className="size-6 rounded-full border border-border-strong shadow-sm"
            style={{ background: `radial-gradient(circle at 30% 30%, rgb(255 255 255 / 0.55), transparent 45%), ${PAINTS[name].color}` }}
          />
        </button>
      ))}
    </div>
  );
}

/**
 * What the smoke reveals: the opening of the next section (the selected offers). It sits under the 3D stage and
 * only shows once the stage is hidden at the smoke's peak; the real section continues right below the hero.
 */
function RevealLayer({ shown }: { shown: boolean }) {
  const t = useTranslations("Home.reveal");
  return (
    <div
      aria-hidden // decorative copy of the offers heading; the section below carries the real one
      className={cn(
        "absolute inset-0 -z-10 grid place-items-center bg-background px-6 text-center",
        shown ? "visible" : "invisible",
      )}
    >
      <div className={cn("max-w-2xl transition-[opacity,transform] duration-1000 ease-[var(--ease-lux)]", shown ? "translate-y-0 opacity-100" : "translate-y-6 opacity-0")}>
        <p className="text-sm font-semibold tracking-wide text-accent-text">{t("eyebrow")}</p>
        <p className="mt-3 font-display text-4xl font-semibold sm:text-6xl">{t("title")}</p>
        <p className="mx-auto mt-4 max-w-lg text-muted-foreground">{t("body")}</p>
        <ChevronDown aria-hidden className="mx-auto mt-8 size-5 animate-bounce text-muted-foreground" />
      </div>
    </div>
  );
}
