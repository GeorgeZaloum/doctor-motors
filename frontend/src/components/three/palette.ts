/**
 * Colors the WebGL scene reads directly (CSS tokens do not reach shaders). Day = light showroom, night = a dark
 * sky with the car's lights on; the car is deep rosso candy in both. Keep in step with tokens.css.
 */
export const SCENE = {
  day: {
    background: "#e9ebef", // graphite-100
    floor: "#e4e6ea",
    fog: "#e9ebef",
  },
  night: {
    background: "#0e1014", // graphite-950
    floor: "#0b0d10",
    fog: "#0e1014",
  },
} as const;

/** Paint finishes. The car is rosso in both themes (DEFAULT_PAINT in stores.ts); the picker offers all four. */
export const PAINTS = {
  pearl: { color: "#e8e6e1", metalness: 0.55, roughness: 0.32, clearcoat: 1, clearcoatRoughness: 0.04 },
  rosso: { color: "#8e0b22", metalness: 0.6, roughness: 0.28, clearcoat: 1, clearcoatRoughness: 0.03 },
  graphite: { color: "#2a2e36", metalness: 0.7, roughness: 0.35, clearcoat: 1, clearcoatRoughness: 0.05 },
  midnight: { color: "#14213d", metalness: 0.65, roughness: 0.3, clearcoat: 1, clearcoatRoughness: 0.04 },
} as const;

export type PaintName = keyof typeof PAINTS;

/**
 * The launch: sand-coloured dust by day, dark tyre smoke by night (tinted red by the tail lamps),
 * rubber on the floor and orange-white sparks.
 */
export const SMOKE = {
  dust: "#cbbd9f",
  // shader colours are linear: a mid grey reads as night smoke; darker greys get swamped by any red tint
  smoke: "#8b8e95",
  tint: "#ff2238",
  skid: "#0a0a0b",
  spark: "#ffb347",
  /** The full-screen veil: light dust by day, dark smoke by night. */
  veilDay: "#ddd3c1",
  veilNight: "#55585f", // the same grey as the night tyre smoke, so the veil reads as that cloud
} as const;

export const LIGHTS = {
  headlight: "#f4f7ff",
  drl: "#ffffff",
  taillight: "#ff1a36",
  signal: "#ff9a1f",
} as const;
