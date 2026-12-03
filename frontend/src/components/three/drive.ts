import * as THREE from "three";

/**
 * The hero's scroll timeline, 0..1 (from `tourStore`). One place decides when everything happens, so the car,
 * the camera, the particles, the smoke veil and the DOM layers always agree.
 *
 *   0    → 0.38  walk-around (camera stops: hero, face, rear three-quarter, low launch shot)
 *   0.38 → 0.52  burnout: rear wheels spin in place, smoke builds, the body shakes
 *   0.48 → 0.70  launch: the car accelerates out of frame, dust plume, sparks, speed blur
 *   0.60 → 0.82  the smoke rolls over the screen (veil in)
 *   0.82         peak: the screen is all smoke - the 3D stage is swapped for the next section
 *   0.84 → 0.98  the smoke dissolves and reveals it
 */
export const PHASES = {
  tourEnd: 0.38,
  burn: [0.38, 0.52],
  launch: [0.48, 0.7],
  veilIn: [0.6, 0.82],
  peak: 0.82,
  veilOut: [0.84, 0.98],
} as const;

const ss = THREE.MathUtils.smoothstep;
const clamp01 = (v: number) => Math.min(1, Math.max(0, v));

/** Top speed reached over the launch, in metres travelled. */
const RUN = 48;

export interface DriveState {
  /** 0..1 burnout intensity (wheel spin in place, shudder, smoke). */
  burn: number;
  /** 0..1 through the launch. */
  launch: number;
  /** Metres the car has moved forward. */
  distance: number;
  /** 0..1 how fast it is going right now (for dust rate, blur, shake). */
  speed: number;
  /** 0..1 the squat / kick right at take-off. */
  kick: number;
}

export function drive(progress: number): DriveState {
  const burn = ss(progress, PHASES.burn[0], PHASES.burn[0] + 0.05) * (1 - ss(progress, PHASES.burn[1] - 0.02, PHASES.burn[1] + 0.02));
  const launch = clamp01((progress - PHASES.launch[0]) / (PHASES.launch[1] - PHASES.launch[0]));
  const distance = RUN * launch ** 2.4;
  const speed = launch > 0 && launch < 1 ? clamp01(launch ** 1.4 * 1.6) : 0;
  const kick = launch > 0 ? Math.sin(Math.min(1, launch * 5) * Math.PI) : 0;
  return { burn, launch, distance, speed, kick };
}

/** 0 = no smoke on screen, 1 = the whole screen is smoke. */
export function veilCover(progress: number) {
  return Math.min(ss(progress, PHASES.veilIn[0], PHASES.veilIn[1]), 1 - ss(progress, PHASES.veilOut[0], PHASES.veilOut[1]));
}

/** Past the peak the 3D stage is hidden and the next section shows through the thinning smoke. */
export const revealed = (progress: number) => progress >= PHASES.peak;

/**
 * Where the car's emitters are this frame, in world space. The car writes it (its frame callback runs first, it
 * is mounted first); the particles read it.
 */
export const rig = {
  rearLeft: new THREE.Vector3(),
  rearRight: new THREE.Vector3(),
  /** The car's forward direction in world space. */
  forward: new THREE.Vector3(0, 0, 1),
};
