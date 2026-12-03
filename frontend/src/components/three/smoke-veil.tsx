"use client";

import { useEffect, useRef } from "react";
import * as THREE from "three";

import { nightStore } from "@/lib/theme/night";

import { veilCover } from "./drive";
import { SMOKE } from "./palette";
import { tourStore } from "./stores";

const VERTEX = /* glsl */ `#version 300 es
in vec2 aPosition;
void main() { gl_Position = vec4(aPosition, 0.0, 1.0); }`;

const FRAGMENT = /* glsl */ `#version 300 es
precision highp float;
uniform vec2 uResolution;
uniform float uTime;
uniform float uCover;
uniform vec3 uColor;
uniform vec3 uTint;
uniform float uTintAmount;
out vec4 fragColor;

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}
float fbm(vec2 p) {
  float v = 0.0, a = 0.5;
  for (int k = 0; k < 6; k++) { v += a * noise(p); p = p * 2.03 + vec2(17.1, 9.2); a *= 0.5; }
  return v;
}

void main() {
  vec2 uv = gl_FragCoord.xy / uResolution;
  vec2 p = uv * vec2(uResolution.x / uResolution.y, 1.0) * 2.4;
  // billowing: two layers drifting up and sideways at different speeds
  float n = fbm(p + vec2(uTime * 0.06, -uTime * 0.16));
  n = mix(n, fbm(p * 1.9 + vec2(-uTime * 0.11, -uTime * 0.07)), 0.4);
  // thicker near the ground, so the cloud seems to roll up from the floor
  float ground = (1.0 - uv.y) * 0.45;
  float density = n + ground;
  float threshold = mix(1.35, -0.25, uCover);
  float a = smoothstep(threshold - 0.09, threshold + 0.09, density);
  vec3 color = uColor * (0.78 + 0.4 * n);
  color = mix(color, uTint, uTintAmount * smoothstep(0.35, 0.0, uv.y) * n);
  fragColor = vec4(color * a, a);
}`;

function compile(gl: WebGL2RenderingContext, type: number, source: string) {
  const shader = gl.createShader(type)!;
  gl.shaderSource(shader, source);
  gl.compileShader(shader);
  return shader;
}

/**
 * The full-screen smoke that ends the hero: it rolls up from the floor until the screen is all smoke, then tears
 * open with soft edges to reveal the next section. Drawn on its own small WebGL2 canvas above the 3D stage, so the
 * page beneath can show through once the stage is hidden at the peak. Light dust by day, dark smoke at night with
 * a red glow near the floor.
 */
export function SmokeVeil() {
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const node = canvas.current;
    const gl = node?.getContext("webgl2", { premultipliedAlpha: true, alpha: true, antialias: false });
    if (!node || !gl) return;

    const program = gl.createProgram()!;
    gl.attachShader(program, compile(gl, gl.VERTEX_SHADER, VERTEX));
    gl.attachShader(program, compile(gl, gl.FRAGMENT_SHADER, FRAGMENT));
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return;
    gl.useProgram(program);

    const buffer = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    const position = gl.getAttribLocation(program, "aPosition");
    gl.enableVertexAttribArray(position);
    gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0);

    const uniform = (name: string) => gl.getUniformLocation(program, name);
    const u = {
      resolution: uniform("uResolution"),
      time: uniform("uTime"),
      cover: uniform("uCover"),
      color: uniform("uColor"),
      tint: uniform("uTint"),
      tintAmount: uniform("uTintAmount"),
    };
    const day = new THREE.Color(SMOKE.veilDay);
    const night = new THREE.Color(SMOKE.veilNight);
    // This canvas is plain sRGB (no three.js colour management): hand it sRGB values.
    const tint = new THREE.Color(SMOKE.tint).convertLinearToSRGB();
    const color = new THREE.Color();
    gl.uniform3f(u.tint, tint.r, tint.g, tint.b);

    let frame = 0;
    let drawn = false;
    const start = performance.now();
    const render = () => {
      frame = requestAnimationFrame(render);
      const cover = veilCover(tourStore.get());
      if (cover <= 0.001) {
        if (drawn) {
          gl.clearColor(0, 0, 0, 0);
          gl.clear(gl.COLOR_BUFFER_BIT);
          drawn = false;
        }
        return;
      }
      // Half resolution is plenty for soft smoke and keeps the fill cost low.
      const dpr = Math.min(window.devicePixelRatio, 2) * 0.5;
      const width = Math.round(node.clientWidth * dpr);
      const height = Math.round(node.clientHeight * dpr);
      if (node.width !== width || node.height !== height) {
        node.width = width;
        node.height = height;
      }
      gl.viewport(0, 0, width, height);
      const nightAmount = nightStore.get();
      color.copy(day).lerp(night, nightAmount).convertLinearToSRGB();
      gl.uniform2f(u.resolution, width, height);
      gl.uniform1f(u.time, (performance.now() - start) / 1000);
      gl.uniform1f(u.cover, cover);
      gl.uniform3f(u.color, color.r, color.g, color.b);
      gl.uniform1f(u.tintAmount, nightAmount * 0.12);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      drawn = true;
    };
    render();
    return () => cancelAnimationFrame(frame);
  }, []);

  return <canvas ref={canvas} aria-hidden className="pointer-events-none absolute inset-0 size-full" />;
}
