"use client";

import { useSyncExternalStore } from "react";

/**
 * Night progress, 0 = day and 1 = night. One shared value drives both the HTML theme cross-fade and
 * the 3D car's night uniforms (paint, lights), so the user sees a single event.
 */
export const THEME_TRANSITION_MS = 1600;

type Listener = () => void;

let progress = 0;
let frame = 0;
const listeners = new Set<Listener>();

const emit = () => listeners.forEach((listener) => listener());

/** Close match for GSAP's power2.inOut. */
export const easeInOutQuad = (t: number) => (t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2);

/**
 * Pluggable tween. The landing page installs a GSAP tween (power2.inOut) so the 3D car and the
 * page share GSAP's ticker; other pages keep the tiny rAF fallback below (same curve) and never
 * load GSAP.
 */
export type NightAnimator = (from: number, to: number, durationMs: number, onUpdate: (v: number) => void) => () => void;

let animator: NightAnimator | null = null;
let cancelAnimator: (() => void) | null = null;

export const nightStore = {
  get: () => progress,
  set(value: number) {
    cancelAnimationFrame(frame);
    cancelAnimator?.();
    cancelAnimator = null;
    progress = value;
    emit();
  },
  setAnimator(next: NightAnimator | null) {
    animator = next;
  },
  animateTo(target: number, duration = THEME_TRANSITION_MS) {
    cancelAnimationFrame(frame);
    cancelAnimator?.();
    cancelAnimator = null;
    const from = progress;
    if (animator && from !== target && duration > 0) {
      cancelAnimator = animator(from, target, duration, (v) => {
        progress = v;
        emit();
      });
      return;
    }
    if (from === target || duration <= 0) {
      nightStore.set(target);
      return;
    }
    const start = performance.now();
    const step = (now: number) => {
      const t = Math.min(1, (now - start) / duration);
      progress = from + (target - from) * easeInOutQuad(t);
      emit();
      if (t < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
  },
  subscribe(listener: Listener) {
    listeners.add(listener);
    return () => {
      listeners.delete(listener);
    };
  },
};

export function useNightProgress() {
  return useSyncExternalStore(nightStore.subscribe, nightStore.get, () => 0);
}
