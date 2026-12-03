"use client";

import { useGLTF } from "@react-three/drei";
import { useFrame } from "@react-three/fiber";
import { useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";

import { nightStore } from "@/lib/theme/night";

import { drive, rig } from "./drive";
import { LIGHTS, PAINTS, type PaintName, SMOKE } from "./palette";
import { paintStore, tourStore } from "./stores";

export const CAR_URL = "/models/range-rover-sport.glb";

/**
 * The GLB has its nose towards +x and sits slightly off centre (measured). The scene works with the nose
 * towards +z and the car centred on the origin, so the model is turned and shifted once here.
 */
const MODEL_TURN = -Math.PI / 2;
const MODEL_OFFSET: [number, number, number] = [-0.045, 0, 0.335];

/** Lamp positions in the scene's frame (nose +z), measured from the GLB: ±0.65 m apart, 0.96 m up. */
const HEADLAMPS = [new THREE.Vector3(-0.65, 0.96, 2.15), new THREE.Vector3(0.65, 0.96, 2.15)];
/** Wheel radius (m) and the rear tyres' contact patches in the scene frame, measured from the GLB. */
const WHEEL_RADIUS = 0.41;
const REAR_TYRES = [new THREE.Vector3(0.84, 0.12, -1.55), new THREE.Vector3(-0.84, 0.12, -1.55)];

interface CarParts {
  paint: THREE.MeshPhysicalMaterial[];
  headlight?: THREE.MeshStandardMaterial;
  taillight?: THREE.MeshStandardMaterial;
  signal?: THREE.MeshStandardMaterial;
  /** wheel_fl, wheel_fr, wheel_rl, wheel_rr - pivots at the hub, so they spin in place. */
  wheels: THREE.Object3D[];
}

interface WheelRig {
  node: THREE.Object3D;
  rest: THREE.Quaternion;
  /** The car's lateral axis expressed in the wheel's parent space (the GLB's own hierarchy is arbitrary). */
  axis: THREE.Vector3;
  rear: boolean;
}

/** The model's paint is a plain standard material: upgrade it once to clear-coated car paint. */
function toCarPaint(material: THREE.Material): THREE.MeshPhysicalMaterial {
  if (material instanceof THREE.MeshPhysicalMaterial) return material;
  const source = material as THREE.MeshStandardMaterial;
  return new THREE.MeshPhysicalMaterial({
    name: source.name,
    color: source.color,
    metalness: 0.6,
    roughness: 0.3,
    clearcoat: 1,
    clearcoatRoughness: 0.04,
    normalMap: source.normalMap,
  });
}

function collect(scene: THREE.Object3D): CarParts {
  const found: CarParts = { paint: [], wheels: [] };
  const upgraded = new Map<THREE.Material, THREE.MeshPhysicalMaterial>();
  scene.traverse((object) => {
    if (object.name.startsWith("wheel_")) found.wheels.push(object);
    const mesh = object as THREE.Mesh;
    if (!mesh.isMesh) return;
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    const material = mesh.material as THREE.Material;
    const name = material.name;
    if (name === "paint_primary") {
      if (!upgraded.has(material)) upgraded.set(material, toCarPaint(material));
      mesh.material = upgraded.get(material)!;
    } else if (name === "headlight") found.headlight = material as THREE.MeshStandardMaterial;
    else if (name === "taillight") found.taillight = material as THREE.MeshStandardMaterial;
    else if (name === "signal") found.signal = material as THREE.MeshStandardMaterial;
  });
  found.paint = [...upgraded.values()];
  return found;
}

/** Prepares each wheel to spin about the car's lateral axis, whatever transforms sit above it in the GLB. */
function rigWheels(scene: THREE.Object3D, wheels: THREE.Object3D[]): WheelRig[] {
  scene.updateMatrixWorld(true);
  const toScene = scene.matrixWorld.clone().invert();
  return wheels.map((node) => {
    const parentInScene = new THREE.Matrix4().multiplyMatrices(toScene, node.parent!.matrixWorld);
    const axis = new THREE.Vector3(0, 0, 1).transformDirection(parentInScene.clone().invert());
    return { node, rest: node.quaternion.clone(), axis, rear: node.name.includes("_r") };
  });
}

/** A soft additive light cone from a headlamp: visible beams cutting through the night smoke. */
function makeBeamMaterial() {
  return new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    side: THREE.DoubleSide,
    uniforms: { uOpacity: { value: 0 }, uColor: { value: new THREE.Color(LIGHTS.headlight) } },
    vertexShader: /* glsl */ `
      varying float vAlong;
      varying vec3 vNormalView;
      varying vec3 vViewDir;
      void main() {
        vAlong = clamp(length(position) / 9.0, 0.0, 1.0);
        vec4 mv = modelViewMatrix * vec4(position, 1.0);
        vNormalView = normalMatrix * normal;
        vViewDir = -mv.xyz;
        gl_Position = projectionMatrix * mv;
      }`,
    // NaN guard. GPUs compute pow(x, y) as exp2(y * log2(x)): at the cone's far rim the interpolated (1 - vAlong)
    // dips a hair below zero at some viewing angles, log2 of a negative is NaN, and additive blending carries the
    // NaN into the bloom blur, which smeared it over the whole car - the car "blinked out" mid-turn. Every base
    // is clamped to >= 0 and the directions are normalised here with a floor on their length.
    fragmentShader: /* glsl */ `
      uniform float uOpacity;
      uniform vec3 uColor;
      varying float vAlong;
      varying vec3 vNormalView;
      varying vec3 vViewDir;
      vec3 safeNormalize(vec3 v) { return v * inversesqrt(max(dot(v, v), 1e-8)); }
      void main() {
        float facing = clamp(abs(dot(safeNormalize(vNormalView), safeNormalize(vViewDir))), 0.0, 1.0);
        float edge = pow(max(facing, 1e-4), 2.5);
        float fade = pow(max(1.0 - vAlong, 1e-4), 1.8);
        gl_FragColor = vec4(uColor, clamp(uOpacity * fade * edge, 0.0, 1.0));
      }`,
  });
}

function makeBeamGeometry() {
  // apex at the lamp, opening 9 m ahead (+z), tipped slightly down towards the road
  const geometry = new THREE.ConeGeometry(1.5, 9, 40, 1, true);
  geometry.translate(0, -4.5, 0);
  geometry.rotateX(-Math.PI / 2);
  geometry.rotateX(0.07);
  return geometry;
}

/** 0 before `from`, 1 after `to`, smooth in between: lamps switch on one after another as night falls. */
const ramp = (t: number, from: number, to: number) => THREE.MathUtils.smoothstep(t, from, to);

const finish = (name: PaintName) => ({ ...PAINTS[name], color: new THREE.Color(PAINTS[name].color) });
const FINISHES = {
  pearl: finish("pearl"),
  rosso: finish("rosso"),
  graphite: finish("graphite"),
  midnight: finish("midnight"),
};

/**
 * Range Rover Sport 2018 by diw3d (CC BY 4.0, badges covered - see public/models/LICENSE.md).
 * Every frame it reads the night progress, the picked paint and the scroll timeline: pearl by day and deep rosso
 * by night unless the visitor picked a paint; lamps come on in sequence at dusk; in the burnout the rear wheels
 * spin in place, the body shudders and the running lights flicker with the revs; at launch the car squats and
 * pulls away with its wheels turning at road speed, leaving skid marks.
 */
export function Car() {
  const { scene } = useGLTF(CAR_URL);
  const materials = useMemo(() => collect(scene), [scene]);
  const wheels = useRef<WheelRig[]>([]);
  const moving = useRef<THREE.Group>(null);
  const skids = useRef<THREE.Mesh[]>([]);
  const lamps = useRef<(THREE.SpotLight | null)[]>([]);
  const beamMaterial = useMemo(() => makeBeamMaterial(), []);
  const beamGeometry = useMemo(() => makeBeamGeometry(), []);
  const skidMaterial = useMemo(
    () => new THREE.MeshBasicMaterial({ color: SMOKE.skid, transparent: true, opacity: 0, depthWrite: false, side: THREE.DoubleSide }),
    [],
  );
  const skidGeometry = useMemo(() => new THREE.PlaneGeometry(0.3, 1).translate(0, 0.5, 0), []);
  const color = useRef(new THREE.Color(PAINTS.pearl.color));
  const goal = useRef(new THREE.Color());
  const turn = useRef(new THREE.Quaternion());

  useLayoutEffect(() => {
    for (const material of materials.paint) material.envMapIntensity = 1.2;
    for (const lamp of [materials.headlight, materials.taillight, materials.signal]) {
      if (lamp) lamp.toneMapped = false; // lets the lamps go brighter than white, so bloom picks them up
    }
    // The target is the lamp's child, so this is relative to the lamp: down to the floor, ~7 m ahead, spreading out.
    for (const lamp of lamps.current) lamp?.target.position.set(lamp.parent!.position.x * 0.6, -0.9, 7);
    wheels.current = rigWheels(scene, materials.wheels);
  }, [materials, scene]);

  useFrame((state, delta) => {
    const night = nightStore.get();
    const picked = paintStore.get();
    const time = state.clock.elapsedTime;
    const run = drive(tourStore.get());

    // Paint: follow the theme, or ease towards the visitor's pick.
    const a = FINISHES.pearl;
    const b = FINISHES.rosso;
    const target = picked ? FINISHES[picked] : null;
    if (target) goal.current.copy(target.color);
    else goal.current.copy(a.color).lerp(b.color, night);
    color.current.lerp(goal.current, picked ? 1 - Math.exp(-delta * 4) : 1);
    const metalness = target ? target.metalness : THREE.MathUtils.lerp(a.metalness, b.metalness, night);
    const roughness = target ? target.roughness : THREE.MathUtils.lerp(a.roughness, b.roughness, night);
    for (const material of materials.paint) {
      material.color.copy(color.current);
      material.metalness = metalness;
      material.roughness = roughness;
      material.clearcoat = 1;
      material.clearcoatRoughness = 0.04;
    }

    // Lamps, in sequence: running lights (dusk) → headlamps + beams → tail lamps. In the burnout the running
    // lights flicker with the revs and the tail lamps flare.
    const drl = ramp(night, 0.05, 0.35);
    const head = ramp(night, 0.3, 0.7);
    const tail = ramp(night, 0.5, 0.9);
    const revs = run.burn * (0.5 + 0.5 * Math.sin(time * 52) * Math.sin(time * 17));
    if (materials.headlight) {
      materials.headlight.emissive.set(LIGHTS.headlight);
      materials.headlight.emissiveIntensity = 0.6 + drl * 1.5 + head * 6 + revs * 3;
    }
    if (materials.taillight) {
      materials.taillight.emissive.set(LIGHTS.taillight);
      materials.taillight.emissiveIntensity = 0.4 + tail * 5 + run.burn * 4;
    }
    if (materials.signal) {
      materials.signal.emissive.set(LIGHTS.signal);
      materials.signal.emissiveIntensity = 0.3 + tail * 1.5;
    }
    for (const lamp of lamps.current) {
      if (lamp) lamp.intensity = head * 38;
    }
    beamMaterial.uniforms.uOpacity.value = head * 0.06 * (1 + revs * 0.6);
    // Unlit cones are not drawn at all (by day they cost fill rate for nothing).
    beamMaterial.visible = beamMaterial.uniforms.uOpacity.value > 0.0005;

    // Body: burnout shudder and rock, squat at take-off, then forward along the nose.
    const body = moving.current;
    if (body) {
      body.position.set(0, run.burn * 0.012 * Math.sin(time * 38), run.distance);
      body.rotation.set(-0.045 * run.kick, 0, run.burn * 0.014 * Math.sin(time * 23));
      body.updateMatrixWorld();
      body.localToWorld(rig.rearLeft.copy(REAR_TYRES[0]));
      body.localToWorld(rig.rearRight.copy(REAR_TYRES[1]));
      rig.forward.set(0, 0, 1).transformDirection(body.matrixWorld);
    }

    // Wheels: road speed for all four, plus wheelspin at the back in the burnout.
    const roll = -run.distance / WHEEL_RADIUS;
    const spin = -time * 46 * run.burn;
    for (const wheel of wheels.current) {
      turn.current.setFromAxisAngle(wheel.axis, roll + (wheel.rear ? spin : 0));
      wheel.node.quaternion.copy(wheel.rest).premultiply(turn.current);
    }

    // Rubber on the floor: grows from the burnout spot along the launch path.
    skidMaterial.opacity = Math.min(1, run.burn * 2 + run.launch * 4) * THREE.MathUtils.lerp(0.45, 0.8, night);
    skidMaterial.visible = skidMaterial.opacity > 0.001;
    for (const skid of skids.current) skid.scale.y = 0.35 + run.distance * 0.6;
  });

  return (
    <group>
      {REAR_TYRES.map((tyre, index) => (
        <mesh
          key={index}
          ref={(mesh) => {
            if (mesh) skids.current[index] = mesh;
          }}
          geometry={skidGeometry}
          material={skidMaterial}
          position={[tyre.x, 0.006, tyre.z + 0.1]}
          rotation-x={Math.PI / 2}
          renderOrder={1}
        />
      ))}
      <group ref={moving}>
        <group rotation-y={MODEL_TURN}>
          <group position={MODEL_OFFSET}>
            <primitive object={scene} />
          </group>
        </group>
        {HEADLAMPS.map((position, index) => (
          <group key={index} position={position}>
            <spotLight
              ref={(light) => {
                lamps.current[index] = light;
              }}
              color={LIGHTS.headlight}
              intensity={0}
              angle={0.42}
              penumbra={0.65}
              distance={14}
              decay={1.6}
            >
              <object3D attach="target" />
            </spotLight>
            <mesh geometry={beamGeometry} material={beamMaterial} renderOrder={2} />
          </group>
        ))}
      </group>
    </group>
  );
}

useGLTF.preload(CAR_URL);
