import { Skeleton } from "@/components/ui/skeleton";

/** Shown while the showroom reads the backend (first visit, or a filter that is not cached yet). */
export default function Loading() {
  return (
    <main id="main" aria-busy className="min-h-dvh bg-background pb-24 pt-28 sm:pt-32">
      <div className="mx-auto max-w-7xl px-5 sm:px-8">
        <Skeleton className="h-4 w-28" />
        <Skeleton className="mt-4 h-12 w-72" />
        <Skeleton className="mt-4 h-5 w-96 max-w-full" />
        <div className="mt-10 grid gap-8 lg:grid-cols-[17rem_1fr]">
          <div className="hidden gap-5 lg:grid">
            {Array.from({ length: 8 }, (_, i) => (
              <Skeleton key={i} className="h-16" />
            ))}
          </div>
          <ul className="grid gap-6 sm:grid-cols-2 xl:grid-cols-3">
            {Array.from({ length: 6 }, (_, i) => (
              <li key={i} className="overflow-hidden rounded-[var(--radius-xl)] border border-border bg-surface">
                <Skeleton className="aspect-[16/10] rounded-none" />
                <div className="grid gap-3 p-5">
                  <Skeleton className="h-5 w-2/3" />
                  <Skeleton className="h-4 w-1/3" />
                  <Skeleton className="mt-3 h-8 w-1/2" />
                </div>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </main>
  );
}
