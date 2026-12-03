"use client";

import { useSyncExternalStore } from "react";

import type { PaintName } from "./palette";

/** A tiny external store: the DOM writes, the WebGL frame loop reads without React re-rendering the scene. */
function createStore<T>(initial: T) {
  let value = initial;
  const listeners = new Set<() => void>();
  return {
    get: () => value,
    set(next: T) {
      if (Object.is(next, value)) return;
      value = next;
      listeners.forEach((listener) => listener());
    },
    subscribe(listener: () => void) {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
  };
}

/** The car's paint: rosso by day and by night (the brand colour); visitors may try the others. */
export const DEFAULT_PAINT: PaintName = "rosso";
export const paintStore = createStore<PaintName>(DEFAULT_PAINT);

/** How far the visitor has scrolled through the hero's camera tour, 0..1. */
export const tourStore = createStore(0);

export function usePaint() {
  return useSyncExternalStore(paintStore.subscribe, paintStore.get, () => DEFAULT_PAINT);
}

export function useTour() {
  return useSyncExternalStore(tourStore.subscribe, tourStore.get, () => 0);
}

/**
 * A derived value of the tour (a flag or a step). The component re-renders only when the derived value changes,
 * not on every scroll frame. `select` must be a stable function (module level).
 */
export function useTourValue<T>(select: (progress: number) => T) {
  return useSyncExternalStore(tourStore.subscribe, () => select(tourStore.get()), () => select(0));
}

/**
 * When the live 3D stage took over from the poster (performance.now() ms), or null while the poster still shows.
 * Until then the turntable holds the poster's exact pose, so the cross-fade has nothing to jump.
 */
export const stageShownAt = createStore<number | null>(null);
