"use client";

import { useTheme } from "next-themes";
import { useCallback, useEffect, useRef } from "react";

import { nightStore, THEME_TRANSITION_MS } from "./night";

export type ThemeChoice = "light" | "dark" | "system";

const TRANSITION_CLASS = "theme-transition";

const prefersReducedMotion = () =>
  typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/**
 * Rendered once (in AppProviders). When the resolved theme changes it starts both halves of the
 * day/night event at the same moment: the night store tween (→ 3D `uNight` in F1) and the end of
 * the HTML cross-fade window. The first resolution snaps without animation.
 */
export function ThemeSync() {
  const { resolvedTheme } = useTheme();
  const first = useRef(true);

  useEffect(() => {
    if (!resolvedTheme) return;
    const target = resolvedTheme === "dark" ? 1 : 0;
    const root = document.documentElement;

    if (first.current || prefersReducedMotion()) {
      first.current = false;
      root.classList.remove(TRANSITION_CLASS);
      nightStore.set(target);
      return;
    }

    nightStore.animateTo(target, THEME_TRANSITION_MS);
    // System-driven changes (OS switches theme) get the same cross-fade as a click.
    root.classList.add(TRANSITION_CLASS);
    const id = window.setTimeout(() => root.classList.remove(TRANSITION_CLASS), THEME_TRANSITION_MS + 100);
    return () => window.clearTimeout(id);
  }, [resolvedTheme]);

  return null;
}

/** Theme state plus a switch that opens the cross-fade window before the colors change. */
export function useThemeSwitch() {
  const { theme, resolvedTheme, setTheme } = useTheme();

  const switchTheme = useCallback(
    (next: ThemeChoice) => {
      if (!prefersReducedMotion()) document.documentElement.classList.add(TRANSITION_CLASS);
      setTheme(next);
    },
    [setTheme],
  );

  return { theme: (theme ?? "system") as ThemeChoice, resolvedTheme, switchTheme };
}
