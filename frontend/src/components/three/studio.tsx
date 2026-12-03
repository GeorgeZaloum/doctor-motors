"use client";

import { ContactShadows, Environment, Lightformer, MeshReflectorMaterial, PerformanceMonitor } from "@react-three/drei";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { Bloom, ChromaticAberration, EffectComposer, ToneMapping } from "@react-three/postprocessing";
import { type ChromaticAberrationEffect, ToneMappingMode } from "postprocessing";
import { memo, Suspense, useEffect, useRef, useState, useSyncExternalStore } from "react";
import * as THREE from "three";

import { nightStore } from "@/lib/theme/night";

import { Car } from "./car";
import { drive, rig } from "./drive";
import { Dust, Sparks } from "./dust";
import { SCENE } from "./palette";
import { stageShownAt, tourStore } from "./stores";

/** The car's resting angle while the camera tours it (nose towards the lower left of the screen). */
const REST = -0.6;
const FOG = { near: 11, far: 24 };

/**
 * Camera tour, in the car's own frame: azimuth from the nose, elevation, distance, aim height.
 * 0 = the hero shot (aim above the roof, so the car sits under the headline), then the face, the rear
 * three-quarter, and the low launch shot just behind the car (it holds there while the car burns out and
 * leaves - see drive.ts for the timeline).
 */
const STOPS = [
  { at: 0, azimuth: 1.2, elevation: 0.19, radius: 14.5, aim: 2.35 },
  { at: 0.12, azimuth: 0.42, elevation: 0.08, radius: 10, aim: 0.95 },
  { at: 0.26, azimuth: 2.55, elevation: 0.15, radius: 11.5, aim: 0.95 },
  { at: 0.38, azimuth: 2.15, elevation: 0.07, radius: 10.5, aim: 0.85 },
] as const;

function tourPose(progress: number) {
  const p = THREE.MathUtils.clamp(progress, 0, 1);
  let i = 0;
  while (i < STOPS.length - 2 && p > STOPS[i + 1].at) i++;
  const from = STOPS[i];
  const to = STOPS[i + 1];
  const t = THREE.MathUtils.smootherstep(p, from.at, to.at);
  const mix = (key: "azimuth" | "elevation" | "radius" | "aim") => THREE.MathUtils.lerp(from[key], to[key], t);
  return { azimuth: mix("azimuth"), elevation: mix("elevation"), radius: mix("radius"), aim: mix("aim") };
}

const KEY_OFFSET = new THREE.Vector3(4, 8, 5);
const carCentre = new THREE.Vector3();

const DAY = { background: new THREE.Color(SCENE.day.background), floor: new THREE.Color(SCENE.day.floor) };
const NIGHT = { background: new THREE.Color(SCENE.night.background), floor: new THREE.Color(SCENE.night.floor) };

/**
 * The showroom: procedural studio light panels (no HDRI download), a reflective floor, soft contact shadows,
 * bloom for the lamps. Day ⇄ night follows the site theme through `nightStore`; the camera tour follows
 * `tourStore`. `still` (reduced motion) keeps the car parked and the camera fixed.
 *
 * It starts hidden behind the hero poster and calls `onReady` only once it can take over without a hitch: the
 * model is in, every shader is compiled (in parallel, off the main thread where the browser can) and a few frames
 * have rendered smoothly. `capture` (dev only, `/?poster=1`) parks everything and saves the poster images.
 */
export const Studio = memo(function Studio({
  onReady,
  still = false,
  capture = false,
}: {
  onReady?: () => void;
  still?: boolean;
  capture?: boolean;
}) {
  const wrapper = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(true);
  const [quality, setQuality] = useState<"high" | "low">("high");
  const shownAt = useSyncExternalStore(stageShownAt.subscribe, stageShownAt.get, () => null);
  const [watching, setWatching] = useState(false);

  // Off screen the scene stops drawing entirely (battery, other sections' smoothness).
  useEffect(() => {
    const node = wrapper.current;
    if (!node) return;
    const observer = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting), { rootMargin: "100px" });
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  // The frame-rate watch starts a few seconds after the stage is on screen: startup work (compiling, uploading
  // textures) would otherwise read as a slow device and drop the quality - a visible rebuild - for nothing.
  useEffect(() => {
    if (shownAt === null || capture) return;
    const timer = window.setTimeout(() => setWatching(true), 4000);
    return () => window.clearTimeout(timer);
  }, [shownAt, capture]);

  const high = quality === "high";
  const speedBlur = useRef<ChromaticAberrationEffect>(null);
  return (
    <div ref={wrapper} className="absolute inset-0">
      <Canvas
        shadows
        dpr={high ? 1.5 : 1}
        frameloop={visible ? "always" : "never"}
        camera={{ position: [6.8, 2.1, 8.6], fov: 30, near: 0.1, far: 80 }}
        gl={{ antialias: true, powerPreference: "high-performance", preserveDrawingBuffer: capture }}
      >
        {/* One way only: flipping high ⇄ low rebuilt the floor mirror, the post-processing buffers and the pixel
            ratio each time, which stuttered and blinked the scene while scrolling. */}
        {watching && <PerformanceMonitor flipflops={1} onDecline={() => setQuality("low")} />}
        <color attach="background" args={[SCENE.day.background]} />
        <fog attach="fog" args={[SCENE.day.fog, FOG.near, FOG.far]} />
        <Suspense fallback={null}>
          <Turntable still={still || capture}>
            <Car />
          </Turntable>
          {!still && !capture && <Dust budget={high ? 1 : 0.4} />}
          {!still && !capture && <Sparks budget={high ? 1 : 0.5} />}
          <Floor reflections={high} />
          <ContactShadows position={[0, 0.005, 0]} opacity={0.55} scale={12} blur={2.4} far={2.5} resolution={512} />
          <StudioLights />
          <Warmup onReady={onReady} />
          {capture && <PosterCapture />}
        </Suspense>
        <NightDirector />
        <CameraRig still={still || capture} />
        <SpeedBlur effect={speedBlur} />
        <EffectComposer multisampling={high ? 4 : 0} enableNormalPass={false}>
          <Bloom mipmapBlur luminanceThreshold={1} luminanceSmoothing={0.2} intensity={high ? 0.9 : 0.6} />
          <ChromaticAberration ref={speedBlur} radialModulation modulationOffset={0.25} offset={[0, 0]} />
          <ToneMapping mode={ToneMappingMode.ACES_FILMIC} />
        </EffectComposer>
      </Canvas>
    </div>
  );
});

/** Soft boxes around and above the car: they draw the long reflections on the paint. */
function StudioLights() {
  return (
    <Environment resolution={256} frames={1}>
      <Lightformer form="rect" intensity={2.4} position={[0, 6, 0]} rotation-x={Math.PI / 2} scale={[10, 4, 1]} />
      <Lightformer form="rect" intensity={1.6} position={[-6, 2, 1]} rotation-y={Math.PI / 2} scale={[10, 2, 1]} />
      <Lightformer form="rect" intensity={1.6} position={[6, 2, -1]} rotation-y={-Math.PI / 2} scale={[10, 2, 1]} />
      <Lightformer form="ring" intensity={1.2} position={[0, 3, 8]} scale={3} />
      <Lightformer form="rect" intensity={0.6} position={[0, 1, -8]} scale={[12, 3, 1]} />
    </Environment>
  );
}

/** Night falls on the whole room at once: sky, fog, floor, the studio light and the key lights. */
function NightDirector() {
  const { scene } = useThree();
  const ambient = useRef<THREE.AmbientLight>(null);
  const key = useRef<THREE.DirectionalLight>(null);
  useFrame(() => {
    const night = nightStore.get();
    if (scene.background instanceof THREE.Color) scene.background.copy(DAY.background).lerp(NIGHT.background, night);
    if (scene.fog instanceof THREE.Fog) scene.fog.color.copy(DAY.background).lerp(NIGHT.background, night);
    scene.environmentIntensity = THREE.MathUtils.lerp(1, 0.22, night);
    const floor = scene.getObjectByName("showroom-floor") as THREE.Mesh | undefined;
    const material = floor?.material as THREE.MeshStandardMaterial | undefined;
    material?.color.copy(DAY.floor).lerp(NIGHT.floor, night);
    if (ambient.current) ambient.current.intensity = THREE.MathUtils.lerp(0.25, 0.04, night);
    const light = key.current;
    if (light) {
      light.intensity = THREE.MathUtils.lerp(1.1, 0.12, night);
      // The light (and its tight shadow box) travel with the car, so the launch keeps its shadow.
      carCentre.copy(rig.rearLeft).add(rig.rearRight).multiplyScalar(0.5).addScaledVector(rig.forward, 1.4).setY(0);
      light.position.copy(carCentre).add(KEY_OFFSET);
      light.target.position.copy(carCentre);
      light.target.updateMatrixWorld();
    }
  });
  return (
    <>
      <ambientLight ref={ambient} intensity={0.25} />
      {/* The shadow box hugs the car (the default spans 500 m of depth: coarse and acne-prone), and a small bias
          keeps panels that turn edge-on to the light from shadowing themselves in stripes. */}
      <directionalLight
        ref={key}
        position={[4, 8, 5]}
        intensity={1.1}
        castShadow
        shadow-mapSize={[1024, 1024]}
        shadow-bias={-0.0004}
        shadow-normalBias={0.02}
        shadow-camera-left={-7}
        shadow-camera-right={7}
        shadow-camera-top={7}
        shadow-camera-bottom={-7}
        shadow-camera-near={1}
        shadow-camera-far={30}
      />
    </>
  );
}

function Floor({ reflections }: { reflections: boolean }) {
  return (
    <mesh name="showroom-floor" rotation-x={-Math.PI / 2} receiveShadow>
      <circleGeometry args={[60, 64]} />
      {reflections ? (
        <MeshReflectorMaterial
          color={SCENE.day.floor}
          resolution={512}
          mixBlur={1}
          mixStrength={2.2}
          blur={[300, 90]}
          roughness={0.9}
          metalness={0.2}
          mirror={0.5}
          depthScale={0.6}
          minDepthThreshold={0.6}
          maxDepthThreshold={1.2}
        />
      ) : (
        <meshStandardMaterial color={SCENE.day.floor} roughness={0.9} />
      )}
    </mesh>
  );
}

/**
 * Turns slowly in the hero shot; parks at its resting angle as soon as the camera tour starts. Until the stage
 * takes over from the poster it holds the poster's pose, then eases into the turn over 1.5 s (no jolt).
 */
function Turntable({ children, still }: { children: React.ReactNode; still: boolean }) {
  const group = useRef<THREE.Group>(null);
  useFrame((_, delta) => {
    const node = group.current;
    if (!node) return;
    const shownAt = stageShownAt.get();
    if (!still && shownAt !== null && tourStore.get() < 0.01) {
      const ease = THREE.MathUtils.smoothstep(performance.now() - shownAt, 0, 1500);
      node.rotation.y += delta * 0.12 * ease;
      return;
    }
    // Park at the nearest turn of the resting angle (never spin back the long way).
    const turns = Math.round((node.rotation.y - REST) / (Math.PI * 2));
    node.rotation.y = THREE.MathUtils.damp(node.rotation.y, REST + turns * Math.PI * 2, 4, delta);
  });
  return (
    <group ref={group} rotation-y={REST}>
      {children}
    </group>
  );
}

/**
 * The camera follows the scroll tour, leans a little towards the pointer and always looks at the car.
 * Tall (portrait) screens pull the camera back and aim higher in the hero shot, so the whole car fits under
 * the headline; the fog moves out with it.
 */
function CameraRig({ still }: { still: boolean }) {
  const { camera, pointer, size, scene } = useThree();
  const goal = useRef(new THREE.Vector3());
  const aim = useRef(new THREE.Vector3(0, STOPS[0].aim, 0));
  const lookAt = useRef(new THREE.Vector3(0, STOPS[0].aim, 0));
  const base = useRef(new THREE.Vector3(6.8, 2.1, 8.6));
  const settled = useRef(false);
  useFrame((state, delta) => {
    const aspect = size.width / size.height;
    const pullBack = Math.max(1, 1.45 / aspect) ** 0.78;
    if (scene.fog instanceof THREE.Fog) {
      scene.fog.near = FOG.near * pullBack;
      scene.fog.far = FOG.far * pullBack;
    }
    const progress = still ? 0 : tourStore.get();
    const pose = tourPose(progress);
    const lean = still ? 0 : 1;
    const azimuth = REST + pose.azimuth + pointer.x * 0.06 * lean;
    const elevation = pose.elevation + pointer.y * 0.03 * lean;
    const radius = pose.radius * pullBack;
    aim.current.set(0, pose.aim + (pullBack - 1) * 1.1 * (1 - Math.min(1, progress / 0.38)), 0);
    goal.current.set(
      Math.sin(azimuth) * Math.cos(elevation) * radius,
      Math.sin(elevation) * radius,
      Math.cos(azimuth) * Math.cos(elevation) * radius,
    );
    // The first frame starts on the pose (the poster's framing) instead of gliding in from the default camera.
    const ease = settled.current ? 1 - Math.exp(-delta * 3) : 1;
    settled.current = true;
    base.current.lerp(goal.current, ease);
    // Shake: the burnout rumble, the kick at take-off, the speed after it.
    const run = drive(progress);
    const time = state.clock.elapsedTime;
    const shake = still ? 0 : run.burn * 0.018 + run.kick * 0.07 + run.speed * 0.02;
    camera.position.set(
      base.current.x + Math.sin(time * 31) * shake,
      base.current.y + Math.sin(time * 47 + 1.3) * shake * 0.7,
      base.current.z + Math.sin(time * 37 + 2.1) * shake,
    );
    lookAt.current.lerp(aim.current, ease);
    camera.lookAt(lookAt.current);
  });
  return null;
}

/**
 * Ready = the model is in (this mounts after Suspense), every shader is compiled, and the stage has drawn a run
 * of smooth frames. compileAsync uses KHR_parallel_shader_compile where the browser has it, so the page (and the
 * intro animation) keeps moving while the GPU driver compiles - the step that froze the screen black on Windows.
 */
function Warmup({ onReady }: { onReady?: () => void }) {
  const { gl, scene, camera } = useThree();
  const compiled = useRef(false);
  const smooth = useRef(0);
  const done = useRef(false);
  const started = useRef(0);

  useEffect(() => {
    let alive = true;
    started.current = performance.now();
    gl.compileAsync(scene, camera)
      .catch(() => undefined) // a driver without the async path still compiles on the first frames below
      .finally(() => {
        if (alive) compiled.current = true;
      });
    return () => {
      alive = false;
    };
  }, [gl, scene, camera]);

  useFrame((_, delta) => {
    if (done.current || !compiled.current) return;
    // Shadows, the floor mirror and the effect chain compile on their first real frames: wait until frames come
    // steadily (under ~40 ms), or give up waiting after 5 s so a slow device still gets the stage.
    smooth.current = delta < 0.04 ? smooth.current + 1 : 0;
    if (smooth.current >= 6 || performance.now() - started.current > 5000) {
      done.current = true;
      onReady?.();
    }
  });
  return null;
}

/**
 * Dev tool: renders the hero pose and saves it as the poster for this orientation and theme
 * (public/posters/hero-{landscape|portrait}-{day|night}.webp) through the dev-only /api/dev/poster route.
 */
function PosterCapture() {
  const { gl } = useThree();
  const frames = useRef(0);
  useFrame(() => {
    frames.current += 1;
    if (frames.current !== 90) return; // the camera has settled, lamps and paint have eased in
    const canvas = gl.domElement;
    const orientation = canvas.clientWidth >= canvas.clientHeight ? "landscape" : "portrait";
    const theme = nightStore.get() > 0.5 ? "night" : "day";
    const image = canvas.toDataURL("image/webp", 0.84);
    void fetch("/api/dev/poster", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: `hero-${orientation}-${theme}`, image }),
    }).then((response) => console.info("[poster]", orientation, theme, response.status));
  });
  return null;
}

/** Speed blur: a radial colour split that grows with the car's speed and spikes at take-off. */
function SpeedBlur({ effect }: { effect: React.RefObject<ChromaticAberrationEffect | null> }) {
  useFrame(() => {
    const run = drive(tourStore.get());
    const amount = run.speed * 0.0035 + run.kick * 0.004;
    effect.current?.offset.set(amount, amount * 0.6);
  });
  return null;
}
