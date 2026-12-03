"use client";

import { Volume2, VolumeX } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useRef, useState } from "react";

import { drive, veilCover } from "@/components/three/drive";
import { tourStore } from "@/components/three/stores";
import { type EngineState, EngineSound } from "@/lib/sound/engine";
import { cn } from "@/lib/utils";

/** The engine as the scroll timeline drives it: idle → burnout at the limiter → launch through two gears. */
function engineState(progress: number, time: number): EngineState {
  const run = drive(progress);
  const idle = 850 + Math.sin(time * 2.1) * 25;
  const burn = run.burn > 0 ? 850 + run.burn * (5200 + Math.sin(time * 9) * 400) : 0;
  let launch = 0;
  if (run.launch > 0 && run.launch < 1) {
    launch =
      run.launch < 0.35
        ? 3200 + (run.launch / 0.35) * 3400 // first gear, up to the shift (the sparks)
        : 3800 + ((run.launch - 0.35) / 0.65) * 2800; // second gear
  }
  const accelerating = run.launch > 0 && run.launch < 1;
  return {
    rpm: Math.max(idle, burn, launch),
    throttle: Math.max(0.06, run.burn, accelerating ? 1 : 0),
    screech: run.burn,
    // fades as the car drives away and as the smoke takes the screen
    presence: (1 / (1 + run.distance * 0.06)) * (1 - veilCover(progress) * 0.85),
  };
}

/**
 * Engine sound, off by default. Browsers only allow sound after a click, so nothing is created or played until the
 * visitor presses this button; it is never switched on automatically (also not from a remembered choice). The
 * sound pauses while the tab is hidden.
 */
export function SoundToggle({ className }: { className?: string }) {
  const t = useTranslations("Home.sound");
  const [on, setOn] = useState(false);
  const engine = useRef<EngineSound | null>(null);

  useEffect(() => {
    if (!on) return;
    let frame = 0;
    const start = performance.now();
    const loop = () => {
      frame = requestAnimationFrame(loop);
      engine.current?.set(engineState(tourStore.get(), (performance.now() - start) / 1000));
    };
    loop();
    const onVisibility = () => {
      if (document.hidden) engine.current?.stop();
      else void engine.current?.start();
    };
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      cancelAnimationFrame(frame);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [on]);

  useEffect(() => () => engine.current?.dispose(), []);

  const toggle = () => {
    if (on) {
      engine.current?.stop();
      setOn(false);
      return;
    }
    engine.current ??= new EngineSound();
    void engine.current.start();
    setOn(true);
  };

  const label = on ? t("off") : t("on");
  return (
    <button
      type="button"
      onClick={toggle}
      aria-pressed={on}
      aria-label={label}
      title={label}
      className={cn(
        "relative grid size-11 place-items-center rounded-full border border-glass-border bg-glass shadow-md backdrop-blur-xl transition-colors hover:text-foreground",
        on ? "text-accent-text" : "text-muted-foreground",
        className,
      )}
    >
      {on ? <Volume2 aria-hidden className="size-5" /> : <VolumeX aria-hidden className="size-5" />}
      {on && <span aria-hidden className="sound-pulse absolute inset-0 rounded-full" />}
    </button>
  );
}
