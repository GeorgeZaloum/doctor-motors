"use client";

/**
 * The hero's engine, synthesised live with Web Audio - no recordings, so nothing to license or download.
 *
 *   firing pulses (V8: 4 per crank turn) → three detuned oscillators → soft clipper → low-pass "exhaust" → master
 *   white noise → band-pass that tracks the firing rate → exhaust rasp (grows with throttle)
 *   white noise → narrow band-pass around 2.4 kHz with a wobble → tyre screech (burnout only)
 *
 * `set()` takes the engine state every frame (rpm, throttle, screech, distance away); every change is smoothed
 * with `setTargetAtTime`, so scrolling never clicks. Nothing is created before `start()`, which must run inside a
 * user gesture (the speaker button) - browsers block sound before that anyway.
 */

export interface EngineState {
  /** Crank speed. Idle ≈ 850, red line ≈ 6800. */
  rpm: number;
  /** 0..1 how hard it is working (louder, brighter, more rasp). */
  throttle: number;
  /** 0..1 tyre screech (burnout). */
  screech: number;
  /** 0..1 master level from the scene (fades as the car drives away and under the smoke). */
  presence: number;
}

const SMOOTH = 0.06;

function noiseBuffer(context: AudioContext) {
  const buffer = context.createBuffer(1, context.sampleRate * 2, context.sampleRate);
  const data = buffer.getChannelData(0);
  for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1;
  return buffer;
}

function softClip(amount: number) {
  const curve = new Float32Array(1024);
  for (let i = 0; i < curve.length; i++) {
    const x = (i / (curve.length - 1)) * 2 - 1;
    curve[i] = ((1 + amount) * x) / (1 + amount * Math.abs(x));
  }
  return curve;
}

export class EngineSound {
  private context: AudioContext | null = null;
  private master!: GainNode;
  private oscillators: OscillatorNode[] = [];
  private body!: BiquadFilterNode;
  private bodyGain!: GainNode;
  private rasp!: BiquadFilterNode;
  private raspGain!: GainNode;
  private screech!: BiquadFilterNode;
  private screechGain!: GainNode;
  private sources: AudioScheduledSourceNode[] = [];
  /** The start-up plays out before the scroll timeline takes over. */
  private holdUntil = 0;

  get running() {
    return this.context?.state === "running";
  }

  /** Builds the graph (first call) and plays the start-up: starter whine, catch, rev, settle to idle. */
  async start() {
    if (!this.context) this.build();
    const context = this.context!;
    await context.resume();
    const now = context.currentTime;
    this.master.gain.cancelScheduledValues(now);
    this.master.gain.setValueAtTime(0, now);
    this.master.gain.linearRampToValueAtTime(0.9, now + 0.15);
    this.starter(now);
    // the engine catches after the starter, flares, then settles
    this.rev(now + 0.55, 2600, 0.25);
    this.rev(now + 0.85, 850, 0.6);
    this.holdUntil = now + 1.6;
  }

  stop() {
    const context = this.context;
    if (!context) return;
    const now = context.currentTime;
    this.master.gain.cancelScheduledValues(now);
    this.master.gain.setTargetAtTime(0, now, 0.08);
    window.setTimeout(() => void context.suspend(), 400);
  }

  /** Per-frame state from the scroll timeline. */
  set({ rpm, throttle, screech, presence }: EngineState) {
    const context = this.context;
    if (!context || context.state !== "running") return;
    const now = context.currentTime;
    if (now < this.holdUntil) return;
    const firing = (rpm / 60) * 4; // V8: four power strokes per crank revolution
    this.oscillators[0].frequency.setTargetAtTime(firing, now, SMOOTH);
    this.oscillators[1].frequency.setTargetAtTime(firing * 0.5, now, SMOOTH);
    this.oscillators[2].frequency.setTargetAtTime(firing * 2.01, now, SMOOTH);
    this.body.frequency.setTargetAtTime(180 + rpm * 0.32 + throttle * 900, now, SMOOTH);
    this.bodyGain.gain.setTargetAtTime((0.22 + throttle * 0.35) * presence, now, SMOOTH);
    this.rasp.frequency.setTargetAtTime(firing * 3, now, SMOOTH);
    this.raspGain.gain.setTargetAtTime(throttle * 0.12 * presence, now, SMOOTH);
    this.screechGain.gain.setTargetAtTime(screech * 0.09 * presence, now, SMOOTH);
  }

  /** Stops everything and frees the audio device (component unmount). */
  dispose() {
    for (const source of this.sources) source.stop();
    void this.context?.close();
    this.context = null;
  }

  private build() {
    const context = new AudioContext();
    this.context = context;
    this.master = context.createGain();
    this.master.gain.value = 0;
    const compressor = context.createDynamicsCompressor();
    compressor.threshold.value = -14;
    compressor.ratio.value = 4;
    this.master.connect(compressor).connect(context.destination);

    // Engine body: three detuned oscillators → soft clip → low-pass
    const mix = context.createGain();
    mix.gain.value = 0.35;
    const types: OscillatorType[] = ["sawtooth", "square", "sawtooth"];
    const levels = [0.6, 0.5, 0.18];
    this.oscillators = types.map((type, index) => {
      const oscillator = context.createOscillator();
      oscillator.type = type;
      oscillator.frequency.value = 56;
      oscillator.detune.value = index === 2 ? 7 : 0;
      const gain = context.createGain();
      gain.gain.value = levels[index];
      oscillator.connect(gain).connect(mix);
      oscillator.start();
      this.sources.push(oscillator);
      return oscillator;
    });
    // a slow lope in the idle (uneven firing), like a big V8
    const lope = context.createOscillator();
    lope.frequency.value = 3.3;
    const lopeDepth = context.createGain();
    lopeDepth.gain.value = 9;
    lope.connect(lopeDepth).connect(this.oscillators[0].detune);
    lope.start();
    this.sources.push(lope);

    const clip = context.createWaveShaper();
    clip.curve = softClip(6);
    clip.oversample = "2x";
    this.body = context.createBiquadFilter();
    this.body.type = "lowpass";
    this.body.Q.value = 1.4;
    this.bodyGain = context.createGain();
    this.bodyGain.gain.value = 0;
    mix.connect(clip).connect(this.body).connect(this.bodyGain).connect(this.master);

    // Exhaust rasp and tyre screech share one looping noise source
    const noise = context.createBufferSource();
    noise.buffer = noiseBuffer(context);
    noise.loop = true;
    noise.start();
    this.sources.push(noise);

    this.rasp = context.createBiquadFilter();
    this.rasp.type = "bandpass";
    this.rasp.Q.value = 2.2;
    this.raspGain = context.createGain();
    this.raspGain.gain.value = 0;
    noise.connect(this.rasp).connect(this.raspGain).connect(this.master);

    this.screech = context.createBiquadFilter();
    this.screech.type = "bandpass";
    this.screech.frequency.value = 2400;
    this.screech.Q.value = 9;
    const wobble = context.createOscillator();
    wobble.frequency.value = 7;
    const wobbleDepth = context.createGain();
    wobbleDepth.gain.value = 260;
    wobble.connect(wobbleDepth).connect(this.screech.frequency);
    wobble.start();
    this.sources.push(wobble);
    this.screechGain = context.createGain();
    this.screechGain.gain.value = 0;
    noise.connect(this.screech).connect(this.screechGain).connect(this.master);
  }

  /** The starter motor: a short rising whine before the engine catches. */
  private starter(at: number) {
    const context = this.context!;
    const whine = context.createOscillator();
    whine.type = "sawtooth";
    whine.frequency.setValueAtTime(140, at);
    whine.frequency.linearRampToValueAtTime(230, at + 0.5);
    const gain = context.createGain();
    gain.gain.setValueAtTime(0, at);
    gain.gain.linearRampToValueAtTime(0.06, at + 0.05);
    gain.gain.linearRampToValueAtTime(0, at + 0.55);
    const filter = context.createBiquadFilter();
    filter.type = "lowpass";
    filter.frequency.value = 900;
    whine.connect(filter).connect(gain).connect(this.master);
    whine.start(at);
    whine.stop(at + 0.6);
  }

  /** Scheduled rev for the start-up (the per-frame `set` takes over afterwards). */
  private rev(at: number, rpm: number, throttle: number) {
    const firing = (rpm / 60) * 4;
    this.oscillators[0].frequency.setTargetAtTime(firing, at, 0.12);
    this.oscillators[1].frequency.setTargetAtTime(firing * 0.5, at, 0.12);
    this.oscillators[2].frequency.setTargetAtTime(firing * 2.01, at, 0.12);
    this.body.frequency.setTargetAtTime(180 + rpm * 0.32 + throttle * 900, at, 0.12);
    this.bodyGain.gain.setTargetAtTime(0.22 + throttle * 0.35, at, 0.12);
    this.raspGain.gain.setTargetAtTime(throttle * 0.12, at, 0.12);
  }
}
