"use client";

import { useFrame, useThree } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import * as THREE from "three";

import { nightStore } from "@/lib/theme/night";

import { drive, rig } from "./drive";
import { SMOKE } from "./palette";
import { tourStore } from "./stores";

/** A fixed pool of particles simulated on the CPU and drawn as soft point sprites. */
class Pool {
  readonly position: Float32Array;
  readonly velocity: Float32Array;
  readonly age: Float32Array;
  readonly life: Float32Array;
  readonly size: Float32Array;
  readonly seed: Float32Array;
  readonly alpha: Float32Array;
  readonly drawSize: Float32Array;
  private next = 0;

  constructor(readonly count: number) {
    this.position = new Float32Array(count * 3);
    this.velocity = new Float32Array(count * 3);
    this.age = new Float32Array(count).fill(1e9);
    this.life = new Float32Array(count).fill(1);
    this.size = new Float32Array(count);
    this.seed = Float32Array.from({ length: count }, () => Math.random());
    this.alpha = new Float32Array(count);
    this.drawSize = new Float32Array(count);
  }

  spawn(x: number, y: number, z: number, vx: number, vy: number, vz: number, life: number, size: number) {
    const i = this.next;
    this.next = (this.next + 1) % this.count;
    this.position.set([x, y, z], i * 3);
    this.velocity.set([vx, vy, vz], i * 3);
    this.age[i] = 0;
    this.life[i] = life;
    this.size[i] = size;
  }
}

const POINT_VERTEX = /* glsl */ `
  attribute float aAlpha;
  attribute float aSize;
  attribute float aSeed;
  uniform float uScale;
  varying float vAlpha;
  varying float vSeed;
  void main() {
    vec4 mv = modelViewMatrix * vec4(position, 1.0);
    gl_Position = projectionMatrix * mv;
    gl_PointSize = min(aSize * uScale / max(0.1, -mv.z), 520.0);
    // anything drifting right up to the lens fades out instead of filling the screen
    vAlpha = aAlpha * smoothstep(1.5, 4.5, -mv.z);
    vSeed = aSeed;
  }`;

const SMOKE_FRAGMENT = /* glsl */ `
  uniform vec3 uColor;
  uniform vec3 uTint;
  uniform float uTintAmount;
  varying float vAlpha;
  varying float vSeed;
  float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
  }
  void main() {
    vec2 c = gl_PointCoord - 0.5;
    float n = noise(c * 4.0 + vSeed * 17.0) * 0.6 + noise(c * 9.0 - vSeed * 5.0) * 0.4;
    float r = length(c) * 2.0 + (n - 0.5) * 0.55;
    float a = smoothstep(1.0, 0.15, r) * vAlpha;
    if (a < 0.004) discard;
    vec3 color = mix(uColor * (0.8 + 0.35 * n), uTint, uTintAmount * (0.5 + 0.5 * n));
    gl_FragColor = vec4(color, a);
  }`;

const SPARK_FRAGMENT = /* glsl */ `
  uniform vec3 uColor;
  varying float vAlpha;
  varying float vSeed;
  void main() {
    float r = length(gl_PointCoord - 0.5) * 2.0;
    float core = smoothstep(1.0, 0.0, r);
    if (core * vAlpha < 0.01) discard;
    gl_FragColor = vec4(mix(uColor, vec3(1.0), core * core) * vAlpha * core, vAlpha * core);
  }`;

function makePoints(pool: Pool, fragmentShader: string, blending: THREE.Blending, uniforms: Record<string, THREE.IUniform>) {
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(pool.position, 3).setUsage(THREE.DynamicDrawUsage));
  geometry.setAttribute("aAlpha", new THREE.BufferAttribute(pool.alpha, 1).setUsage(THREE.DynamicDrawUsage));
  geometry.setAttribute("aSize", new THREE.BufferAttribute(pool.drawSize, 1).setUsage(THREE.DynamicDrawUsage));
  geometry.setAttribute("aSeed", new THREE.BufferAttribute(pool.seed, 1));
  const material = new THREE.ShaderMaterial({
    vertexShader: POINT_VERTEX,
    fragmentShader,
    uniforms: { uScale: { value: 1 }, ...uniforms },
    transparent: true,
    depthWrite: false,
    blending,
  });
  const points = new THREE.Points(geometry, material);
  points.frustumCulled = false;
  return points;
}

/** Pixels per metre at distance 1, so point sprites keep their world size. */
function pointScale(camera: THREE.Camera, height: number, dpr: number) {
  const fov = (camera as THREE.PerspectiveCamera).fov ?? 30;
  return (height * dpr) / (2 * Math.tan(THREE.MathUtils.degToRad(fov) / 2));
}

const rand = (min: number, max: number) => min + Math.random() * (max - min);

/**
 * Tyre smoke and dust. The burnout builds a thick cloud at the rear wheels; take-off throws a ring of dust
 * along the floor; the launch leaves a plume that rolls back towards the camera (where the smoke veil takes
 * over). Sand-coloured by day, dark smoke tinted red by the tail lamps at night. `budget` scales the particle
 * count for slow devices.
 */
export function Dust({ budget = 1 }: { budget?: number }) {
  const count = Math.round(2600 * budget);
  const pool = useMemo(() => new Pool(count), [count]);
  const day = useMemo(() => new THREE.Color(SMOKE.dust), []);
  const nightColor = useMemo(() => new THREE.Color(SMOKE.smoke), []);
  const points = useMemo(
    () =>
      makePoints(pool, SMOKE_FRAGMENT, THREE.NormalBlending, {
        uColor: { value: new THREE.Color(SMOKE.dust) },
        uTint: { value: new THREE.Color(SMOKE.tint) },
        uTintAmount: { value: 0 },
      }),
    [pool],
  );
  const lastLaunch = useRef(0);
  const carry = useRef(0);
  const { size, gl } = useThree();

  useFrame(({ camera }, rawDelta) => {
    const delta = Math.min(rawDelta, 1 / 20);
    const run = drive(tourStore.get());
    const night = nightStore.get();
    const material = points.material as THREE.ShaderMaterial;
    material.uniforms.uScale.value = pointScale(camera, size.height, gl.getPixelRatio());
    material.uniforms.uColor.value.copy(day).lerp(nightColor, night);
    material.uniforms.uTintAmount.value = night * 0.04;

    // Emit: per second, scaled by the budget.
    const rate = (run.burn * 520 + run.speed * 900) * budget;
    carry.current += rate * delta;
    const back = rig.forward;
    while (carry.current >= 1) {
      carry.current -= 1;
      const tyre = Math.random() < 0.5 ? rig.rearLeft : rig.rearRight;
      const push = 2 + run.speed * 9;
      pool.spawn(
        tyre.x + rand(-0.15, 0.15),
        tyre.y + rand(-0.05, 0.1),
        tyre.z + rand(-0.15, 0.15),
        -back.x * push + rand(-0.9, 0.9),
        rand(0.3, 1.4) + run.burn * 0.6,
        -back.z * push + rand(-0.9, 0.9),
        rand(1.8, 3.4),
        rand(0.22, 0.5),
      );
    }

    // Take-off: a ring of dust pushed out along the floor, once per pass through the launch.
    if (run.launch > 0 && lastLaunch.current === 0) {
      const ring = Math.round(260 * budget);
      const centre = rig.rearLeft.clone().add(rig.rearRight).multiplyScalar(0.5);
      for (let k = 0; k < ring; k++) {
        const angle = (k / ring) * Math.PI * 2;
        const speed = rand(4, 7);
        pool.spawn(centre.x, 0.08, centre.z, Math.cos(angle) * speed, rand(0.1, 0.5), Math.sin(angle) * speed, rand(1.4, 2.4), rand(0.3, 0.5));
      }
    }
    lastLaunch.current = run.launch;

    // Simulate: drag, a little lift, growth, fade.
    const drag = Math.exp(-1.25 * delta);
    for (let i = 0; i < pool.count; i++) {
      const age = (pool.age[i] += delta);
      const t = age / pool.life[i];
      if (t >= 1) {
        pool.alpha[i] = 0;
        continue;
      }
      const j = i * 3;
      pool.velocity[j] *= drag;
      pool.velocity[j + 1] = pool.velocity[j + 1] * drag + 0.22 * delta;
      pool.velocity[j + 2] *= drag;
      pool.position[j] += pool.velocity[j] * delta;
      pool.position[j + 1] = Math.max(0.02, pool.position[j + 1] + pool.velocity[j + 1] * delta);
      pool.position[j + 2] += pool.velocity[j + 2] * delta;
      pool.drawSize[i] = pool.size[i] * (1 + age * 1.5);
      pool.alpha[i] = (1 - t) ** 1.6 * Math.min(1, age * 5) * THREE.MathUtils.lerp(0.26, 0.3, night);
    }
    const geometry = points.geometry;
    geometry.attributes.position.needsUpdate = true;
    geometry.attributes.aAlpha.needsUpdate = true;
    geometry.attributes.aSize.needsUpdate = true;
  });

  return <primitive object={points} renderOrder={3} />;
}

/** Orange-white sparks thrown from under the rear at take-off and again at the first shift. */
export function Sparks({ budget = 1 }: { budget?: number }) {
  const count = Math.round(220 * budget);
  const pool = useMemo(() => new Pool(count), [count]);
  const points = useMemo(
    () => makePoints(pool, SPARK_FRAGMENT, THREE.AdditiveBlending, { uColor: { value: new THREE.Color(SMOKE.spark) } }),
    [pool],
  );
  const previous = useRef(0);
  const { size, gl } = useThree();

  useFrame(({ camera }, rawDelta) => {
    const delta = Math.min(rawDelta, 1 / 20);
    const run = drive(tourStore.get());
    (points.material as THREE.ShaderMaterial).uniforms.uScale.value = pointScale(camera, size.height, gl.getPixelRatio());

    // Bursts when the launch passes take-off (0) and the first shift (0.35), scrolling forwards only.
    const crossed = (at: number) => previous.current <= at && run.launch > at;
    if (crossed(0.001) || crossed(0.35)) {
      const back = rig.forward;
      for (let k = 0; k < count * 0.5; k++) {
        const tyre = k % 2 ? rig.rearLeft : rig.rearRight;
        const speed = rand(5, 11);
        pool.spawn(
          tyre.x,
          0.05,
          tyre.z,
          -back.x * speed + rand(-2.5, 2.5),
          rand(1.5, 4.5),
          -back.z * speed + rand(-2.5, 2.5),
          rand(0.35, 0.75),
          rand(0.025, 0.05),
        );
      }
    }
    previous.current = run.launch;

    for (let i = 0; i < pool.count; i++) {
      const age = (pool.age[i] += delta);
      const t = age / pool.life[i];
      if (t >= 1) {
        pool.alpha[i] = 0;
        continue;
      }
      const j = i * 3;
      pool.velocity[j + 1] -= 9.8 * delta;
      for (let axis = 0; axis < 3; axis++) pool.position[j + axis] += pool.velocity[j + axis] * delta;
      if (pool.position[j + 1] < 0.01) {
        pool.position[j + 1] = 0.01;
        pool.velocity[j + 1] *= -0.35; // skip off the floor
      }
      pool.drawSize[i] = pool.size[i];
      pool.alpha[i] = (1 - t) ** 0.8;
    }
    const geometry = points.geometry;
    geometry.attributes.position.needsUpdate = true;
    geometry.attributes.aAlpha.needsUpdate = true;
    geometry.attributes.aSize.needsUpdate = true;
  });

  return <primitive object={points} renderOrder={4} />;
}
