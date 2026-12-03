import { cn } from "@/lib/utils";

/** A headlamp. Its beams switch on with night mode (driven by the `.dark` class, so it follows the cross-fade). */
export function HeadlightIcon({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" aria-hidden className={cn("size-5", className)}>
      <path
        d="M10 5.5C6 5.5 3 8.4 3 12s3 6.5 7 6.5c1.4 0 2-1.2 2-3.2v-6.6c0-2-.6-3.2-2-3.2Z"
        stroke="currentColor"
        strokeWidth={1.8}
        strokeLinejoin="round"
        className="transition-[fill] duration-500 dark:fill-current"
      />
      <g
        stroke="currentColor"
        strokeWidth={1.8}
        strokeLinecap="round"
        className="opacity-25 transition-[opacity,transform] duration-500 [transform-box:fill-box] dark:translate-x-0.5 dark:opacity-100 dark:text-accent-text"
      >
        <path d="M15 7.5h6" />
        <path d="M15 12h6" />
        <path d="M15 16.5h6" />
      </g>
    </svg>
  );
}
