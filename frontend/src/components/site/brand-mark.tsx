import { cn } from "@/lib/utils";

/**
 * The Doctor Motors mark: a heartbeat line (the "doctor") that rises into a coupe's roofline (the "motors").
 * The pulse is drawn in the accent color, the car in the current text color.
 */
export function BrandMark({ className, animated = false }: { className?: string; animated?: boolean }) {
  return (
    <svg viewBox="0 0 72 32" fill="none" aria-hidden className={cn("h-8 w-auto", className)}>
      <path
        d="M2 21h11l3.5-7 4.5 13 4-10h4"
        className={cn("stroke-accent", animated && "brand-pulse")}
        strokeWidth={2.6}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M29 17c5 0 8-8.5 18-8.5 7 0 11 4.5 14.5 8.5H68c1.2 0 2 .9 2 2v2.5H29"
        stroke="currentColor"
        strokeWidth={2.6}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="38" cy="23.5" r="3.2" stroke="currentColor" strokeWidth={2.4} />
      <circle cx="61" cy="23.5" r="3.2" stroke="currentColor" strokeWidth={2.4} />
    </svg>
  );
}

export function BrandLogo({ name, className }: { name: string; className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <BrandMark animated />
      <span className="font-display text-lg font-semibold leading-none tracking-wide">{name}</span>
    </span>
  );
}
