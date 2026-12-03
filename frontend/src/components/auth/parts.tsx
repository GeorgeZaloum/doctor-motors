"use client";

import { CircleAlert, CircleCheck, Eye, EyeOff, Info } from "lucide-react";
import { useTranslations } from "next-intl";
import { type ComponentProps, type ReactNode, useEffect, useRef, useState } from "react";

import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

type Tone = "error" | "info" | "success";

const TONE: Record<Tone, { icon: typeof Info; className: string }> = {
  error: { icon: CircleAlert, className: "border-destructive/30 bg-destructive/8 text-destructive" },
  info: { icon: Info, className: "border-border bg-surface-2 text-foreground [&>svg]:text-accent-text" },
  success: { icon: CircleCheck, className: "border-success/30 bg-success/8 text-foreground [&>svg]:text-success" },
};

/** A message above a form. Errors take focus so screen readers announce them and keyboards start there. */
export function FormAlert({ tone, children, action }: { tone: Tone; children: ReactNode; action?: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (tone === "error") ref.current?.focus();
  }, [tone, children]);
  const { icon: Icon, className } = TONE[tone];
  return (
    <div
      ref={ref}
      tabIndex={tone === "error" ? -1 : undefined}
      role={tone === "error" ? "alert" : "status"}
      className={cn("flex items-start gap-3 rounded-lg border px-4 py-3 text-sm outline-none", className)}
    >
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div className="grid gap-2">
        <p>{children}</p>
        {action}
      </div>
    </div>
  );
}

/** Password field with a show/hide toggle. Always LTR: a password is typed the same way in both languages. */
export function PasswordInput({ className, ...props }: Omit<ComponentProps<typeof Input>, "type">) {
  const t = useTranslations("Auth");
  const [visible, setVisible] = useState(false);
  return (
    // The wrapper is LTR too, so the toggle and the input's end padding sit on the same side in Arabic.
    <div className="relative" dir="ltr">
      <Input {...props} type={visible ? "text" : "password"} className={cn("pe-12 text-start", className)} />
      <button
        type="button"
        onClick={() => setVisible((value) => !value)}
        aria-label={visible ? t("hide") : t("show")}
        aria-pressed={visible}
        className="absolute inset-y-0 end-0 grid w-11 place-items-center rounded-e-md text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring"
      >
        {visible ? <EyeOff className="size-4" aria-hidden /> : <Eye className="size-4" aria-hidden />}
      </button>
    </div>
  );
}

/** An email or other LTR value inside a sentence: first-strong isolate, so it never jumbles Arabic text. */
export const isolate = (value: string) => `⁨${value}⁩`;

export function FormHeading({ title, subtitle }: { title: ReactNode; subtitle?: ReactNode }) {
  return (
    <div className="grid gap-2">
      <h1 className="font-display text-3xl font-semibold tracking-tight sm:text-4xl">{title}</h1>
      {subtitle ? <p className="text-muted-foreground">{subtitle}</p> : null}
    </div>
  );
}
