"use client";

import { type ReactNode, useEffect, useRef, useState } from "react";

import { cn } from "@/lib/utils";

import { useReducedMotion } from "./motion";

/** True once the element has scrolled into view (and stays true). */
export function useInView<T extends Element>(margin = "0px 0px -12% 0px") {
  const ref = useRef<T>(null);
  const [shown, setShown] = useState(false);
  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setShown(true);
          observer.disconnect();
        }
      },
      { rootMargin: margin },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, [margin]);
  return { ref, shown };
}

/**
 * Children marked `data-rise` slide up and fade in, one after another, when the group scrolls into view (CSS
 * transitions; the stagger comes from each child's `--i`). Content is visible without JavaScript and with
 * reduced motion.
 */
export function RiseGroup({ children, className, as: Tag = "div" }: { children: ReactNode; className?: string; as?: "div" | "ul" }) {
  const { ref, shown } = useInView<HTMLDivElement & HTMLUListElement>();
  const reduced = useReducedMotion();
  return (
    <Tag ref={ref} data-rise-group={reduced ? undefined : shown ? "shown" : "waiting"} className={cn(className)}>
      {children}
    </Tag>
  );
}

/** Counts from 0 to `value` once visible (ease-out, ~1.6 s). Shows the final number to screen readers at once. */
export function CountUp({ value, format = (v: number) => String(v), className }: { value: number; format?: (v: number) => string; className?: string }) {
  const { ref, shown } = useInView<HTMLSpanElement>();
  const reduced = useReducedMotion();
  const [current, setCurrent] = useState(0);
  useEffect(() => {
    if (!shown || reduced) return;
    let frame = 0;
    const start = performance.now();
    const step = (now: number) => {
      const t = Math.min(1, (now - start) / 1600);
      setCurrent(Math.round(value * (1 - (1 - t) ** 3)));
      if (t < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [shown, reduced, value]);
  return (
    <span ref={ref} className={className}>
      <span aria-hidden>{format(reduced ? value : current)}</span>
      <span className="sr-only">{format(value)}</span>
    </span>
  );
}
