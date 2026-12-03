"use client";

import { useId } from "react";

import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { cn } from "@/lib/utils";

/** Radix Select cannot hold "", so "no choice" travels as this value. */
const ANY = "__any";

export interface SelectOption {
  value: string;
  label: string;
}

/**
 * A labelled dropdown for filters and search bars: the label sits above, the current choice in the box,
 * and the first item (`anyLabel`) clears it. `value` "" means nothing chosen.
 */
export function FilterSelect({
  label,
  value,
  onChange,
  options,
  anyLabel,
  placeholder,
  disabled,
  className,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: SelectOption[];
  /** First item that clears the choice; leave out when a choice is required. */
  anyLabel?: string;
  placeholder?: string;
  disabled?: boolean;
  className?: string;
}) {
  const id = useId();
  return (
    <div className={cn("grid min-w-0 gap-1.5", className)}>
      <label htmlFor={id} className="text-xs font-semibold text-muted-foreground">
        {label}
      </label>
      <Select value={value || (anyLabel ? ANY : undefined)} onValueChange={(next) => onChange(next === ANY ? "" : next)} disabled={disabled}>
        <SelectTrigger id={id} className={cn("h-11 rounded-lg bg-background/60 text-sm", value && anyLabel && "border-accent/60")}>
          <SelectValue placeholder={placeholder ?? anyLabel} />
        </SelectTrigger>
        <SelectContent className="max-h-80">
          {anyLabel ? <SelectItem value={ANY}>{anyLabel}</SelectItem> : null}
          {options.map((option) => (
            <SelectItem key={option.value} value={option.value}>
              {option.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}
