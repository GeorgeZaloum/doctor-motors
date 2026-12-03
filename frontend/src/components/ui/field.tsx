import { CircleAlert } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

import { Label } from "./label";

/**
 * Accessibility attributes for a control inside <Field>: id, aria-invalid and aria-describedby
 * pointing at the error (when present) or the helper text.
 */
export function fieldIds(name: string, { error, help }: { error?: unknown; help?: unknown }) {
  const describedBy = error ? `${name}-error` : help ? `${name}-help` : undefined;
  return { id: name, "aria-invalid": error ? true : undefined, "aria-describedby": describedBy } as const;
}

/** Visible label + control + helper text, or the error right below the field. */
export function Field({
  name,
  label,
  help,
  error,
  optionalLabel,
  className,
  children,
}: {
  name: string;
  label: ReactNode;
  help?: ReactNode;
  error?: ReactNode;
  optionalLabel?: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  return (
    // content-start: beside a taller neighbour (one with helper text) the field is stretched to the row's
    // height; without it that extra height is shared out between label and input and they drift apart.
    <div className={cn("grid content-start gap-2", className)} data-invalid={error ? true : undefined}>
      <div className="flex items-baseline justify-between gap-2">
        <Label htmlFor={name}>{label}</Label>
        {optionalLabel ? <span className="text-xs text-muted-foreground">{optionalLabel}</span> : null}
      </div>
      {children}
      {error ? (
        <p id={`${name}-error`} role="alert" className="flex items-center gap-1.5 text-sm text-destructive">
          <CircleAlert className="size-4 shrink-0" aria-hidden />
          {error}
        </p>
      ) : help ? (
        <p id={`${name}-help`} className="text-sm text-muted-foreground">
          {help}
        </p>
      ) : null}
    </div>
  );
}
