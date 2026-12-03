"use client";

import { useSyncExternalStore } from "react";

const subscribeNoop = () => () => {};
const REDUCED = "(prefers-reduced-motion: reduce)";

/**
 * Probed once per page load and cached. React calls a snapshot function on every render, and browsers keep only
 * ~16 WebGL contexts alive - creating a test context per render made the browser drop the 3D stage's own context
 * (the car vanished and came back, and a remount crashed reading the lost context's attributes).
 */
let webglSupport: boolean | undefined;
function hasWebGL() {
  if (webglSupport !== undefined) return webglSupport;
  try {
    const canvas = document.createElement("canvas");
    const gl = canvas.getContext("webgl2") ?? canvas.getContext("webgl");
    webglSupport = Boolean(gl);
    gl?.getExtension("WEBGL_lose_context")?.loseContext(); // free the probe context right away
  } catch {
    webglSupport = false;
  }
  return webglSupport;
}

function subscribeReducedMotion(callback: () => void) {
  const query = window.matchMedia(REDUCED);
  query.addEventListener("change", callback);
  return () => query.removeEventListener("change", callback);
}

/** Whether this browser can draw the 3D hero. `false` on the server. */
export function useWebGL() {
  return useSyncExternalStore(subscribeNoop, hasWebGL, () => false);
}

/** The visitor asked their system for less motion. `false` on the server. */
export function useReducedMotion() {
  return useSyncExternalStore(subscribeReducedMotion, () => window.matchMedia(REDUCED).matches, () => false);
}

/**
 * The full landing experience runs: 3D tour, launch and smoke reveal. When it does, the smoke reveal shows the
 * offers heading, so the offers section does not repeat it visually.
 */
export function useTouring() {
  const webgl = useWebGL();
  const reduced = useReducedMotion();
  return webgl && !reduced;
}
