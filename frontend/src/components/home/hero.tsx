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

/** The camera stops of the tour that carry a caption (matching STOPS in studio.tsx). */
const CAPTIONS = [
  { at: 0.12, key: "check" },
  { at: 0.26, key: "trade" },
  { at: 0.41, key: "launch" },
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
    <div ref={tour} className={cn("relative", touring && "h-[560vh]")}>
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
        {touring && <Captions />}
        {stage.shown && pickerShown && <PaintPicker />}
        {SOUND_ENABLED && touring && stage.shown && !swapped && <SoundToggle className="absolute bottom-6 start-5 sm:start-8" />}
        {touring && stage.mount && <SmokeVeil />}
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

function Captions() {
  const t = useTranslations("Home.tour");
  const progress = useTour();
  return (
    // Decorative: the sections below carry the same content as real headings for screen readers.
    <div aria-hidden className="pointer-events-none absolute inset-x-0 bottom-28 mx-auto max-w-7xl px-5 sm:bottom-16 sm:px-8">
      {CAPTIONS.map(({ at, key }) => {
        const opacity = clamp01(1 - Math.abs(progress - at) / CAPTION_SPAN);
        return (
          <div
            key={key}
            className="absolute bottom-0 start-5 max-w-sm rounded-2xl border border-glass-border bg-glass p-5 shadow-lg backdrop-blur-xl sm:start-8"
            style={{ opacity, transform: `translateY(${(1 - opacity) * 24}px)`, visibility: opacity === 0 ? "hidden" : undefined }}
          >
            <p className="text-xs font-semibold tracking-wide text-accent-text">{t(`${key}.eyebrow`)}</p>
            <p className="mt-1.5 font-display text-2xl font-semibold">{t(`${key}.title`)}</p>
            <p className="mt-2 text-sm leading-6 text-muted-foreground">{t(`${key}.body`)}</p>
          </div>
        );
      })}
    </div>
  );
}

const clamp01 = (v: number) => Math.min(1, Math.max(0, v));

const PAINT_ORDER: PaintName[] = ["pearl", "rosso", "graphite", "midnight"];

/** Four luxury paints; "auto" follows the theme (pearl by day, rosso by night). */
function PaintPicker() {
  const t = useTranslations("Home.paint");
  const picked = usePaint();
  return (
    <div
      role="radiogroup"
      aria-label={t("label")}
      className="absolute bottom-6 end-5 flex items-center gap-1.5 rounded-full border border-glass-border bg-glass p-1.5 shadow-md backdrop-blur-xl sm:end-8"
    >
      <button
        type="button"
        role="radio"
        aria-checked={picked === null}
        onClick={() => paintStore.set(null)}
        className="h-9 rounded-full px-3 text-xs font-medium text-muted-foreground transition-colors aria-checked:bg-surface aria-checked:text-foreground pointer-coarse:h-11"
      >
        {t("auto")}
      </button>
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
