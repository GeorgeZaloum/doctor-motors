"use client";

import { Search } from "lucide-react";
import { useRouter as useNextRouter, useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { type FormEvent, type ReactNode, useId, useMemo, useState, useTransition } from "react";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { fieldBase, Input, Textarea } from "@/components/ui/input";
import { ApiError, isApiError } from "@/lib/api/errors";
import { useErrorText } from "@/lib/api/error-text";
import { usePathname } from "@/i18n/navigation";
import { bodyFrom, type FieldSpec, type FilterSpec, type GroupedChoice, type Method } from "@/lib/staff/form";
import { cn } from "@/lib/utils";

/** Only backend API paths, nothing else, can be called from a staff form. */
const SAFE_PATH = /^\/api\/v1\/[a-z0-9\-_/]+\/(\?[\w=&%.-]*)?$/;

/** Sends one staff change through the BFF and returns the unwrapped data (throws ApiError on failure). */
export async function staffSend<T = unknown>(method: Method, path: string, body?: Record<string, unknown> | FormData): Promise<T> {
  if (!SAFE_PATH.test(path)) throw new ApiError({ status: 400, code: "bad_path", message: "Bad path." });
  let response: Response;
  try {
    response = await fetch(path, {
      method,
      headers: body instanceof FormData ? undefined : { "Content-Type": "application/json", Accept: "application/json" },
      body: body instanceof FormData ? body : body ? JSON.stringify(body) : undefined,
      credentials: "same-origin",
    });
  } catch {
    throw new ApiError({ status: 0, code: "network_error", message: "Network error." });
  }
  if (response.status === 401) {
    const [, locale] = window.location.pathname.split("/");
    window.location.assign(`/${locale}/login?next=${encodeURIComponent(window.location.pathname.slice(locale.length + 1))}&expired=1`);
  }
  if (response.status === 204) return undefined as T;
  const payload = (await response.json().catch(() => null)) as
    | { success?: boolean; data?: T; error?: { code?: string; message?: string; details?: unknown } }
    | null;
  if (!response.ok || payload?.success === false) {
    throw new ApiError({
      status: response.status,
      code: payload?.error?.code ?? `http_${response.status}`,
      message: payload?.error?.message ?? response.statusText,
      details: payload?.error?.details,
    });
  }
  return (payload?.data ?? payload) as T;
}

/** Staff see the backend's own rule message when there is no translated one (it names the exact rule). */
function useStaffError() {
  const known = useErrorText();
  const t = useTranslations("Errors");
  return (failure: unknown): string => {
    const text = known(failure);
    if (isApiError(failure) && text === t("generic") && failure.status >= 400 && failure.status < 500 && failure.message) {
      return failure.message;
    }
    return text;
  };
}

function useRefresh() {
  const router = useNextRouter();
  const [pending, start] = useTransition();
  return { pending, refresh: () => start(() => router.refresh()) };
}

type Variant = "outline" | "ghost" | "accent" | "destructive" | "primary" | "secondary";

/** A one-click change (optionally confirmed), then the page re-reads its data. */
export function ActionButton({
  method = "POST",
  path,
  body,
  label,
  confirm,
  variant = "outline",
  icon,
  go,
}: {
  method?: Method;
  path: string;
  body?: Record<string, unknown>;
  label: string;
  confirm?: string;
  variant?: Variant;
  icon?: ReactNode;
  /** Navigate here afterwards instead of refreshing ("{id}" is replaced by the new record's id). */
  go?: string;
}) {
  const errorText = useStaffError();
  const { pending, refresh } = useRefresh();
  const router = useNextRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  return (
    <span className="inline-grid gap-1">
      <Button
        size="sm"
        variant={variant}
        loading={busy || pending}
        onClick={async () => {
          if (confirm && !window.confirm(confirm)) return;
          setBusy(true);
          setError(null);
          try {
            const data = await staffSend<{ id?: number }>(method, path, body);
            if (go) router.push(go.replace("{id}", String(data?.id ?? "")));
            else refresh();
          } catch (failure) {
            setError(errorText(failure));
          } finally {
            setBusy(false);
          }
        }}
      >
        {icon}
        {label}
      </Button>
      {error ? (
        <span role="alert" className="max-w-xs text-xs text-destructive">
          {error}
        </span>
      ) : null}
    </span>
  );
}

function FieldControl({ field, error, values, setValue }: { field: FieldSpec; error?: string; values: Record<string, string>; setValue: (name: string, value: string) => void }) {
  const common = {
    id: field.name,
    name: field.name,
    required: field.required,
    "aria-invalid": error ? true : undefined,
    "aria-describedby": error ? `${field.name}-error` : field.help ? `${field.name}-help` : undefined,
  } as const;
  const initial = typeof field.value === "string" ? field.value : field.value == null ? "" : String(field.value);
  switch (field.kind) {
    case "textarea":
      return <Textarea {...common} defaultValue={initial} placeholder={field.placeholder} rows={3} />;
    case "select": {
      const parent = field.dependsOn ? values[field.dependsOn] : undefined;
      const options = (field.options as GroupedChoice[] | undefined)?.filter((o) => !field.dependsOn || o.group === parent) ?? [];
      return (
        <select
          {...common}
          className={cn(fieldBase, "h-11")}
          value={values[field.name] ?? initial}
          onChange={(event) => setValue(field.name, event.target.value)}
        >
          <option value="">{field.placeholder ?? "—"}</option>
          {options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      );
    }
    case "multi": {
      const chosen = new Set(Array.isArray(field.value) ? field.value : []);
      return (
        <div className="grid max-h-56 gap-1 overflow-y-auto rounded-md border border-border-strong p-2 sm:grid-cols-2">
          {(field.options ?? []).map((option) => (
            <label key={option.value} className="flex min-h-9 items-center gap-2 rounded px-2 text-sm hover:bg-surface-2">
              <input type="checkbox" name={field.name} value={option.value} defaultChecked={chosen.has(option.value)} className="size-4 accent-accent" />
              {option.label}
            </label>
          ))}
        </div>
      );
    }
    case "checkbox":
      return (
        <label className="flex min-h-11 items-center gap-3 text-sm">
          <input type="checkbox" id={field.name} name={field.name} defaultChecked={field.value === true} className="size-5 accent-accent" />
          {field.help ?? field.label}
        </label>
      );
    case "file":
      return <Input {...common} type="file" accept="image/jpeg,image/png,image/webp" className="pt-2" />;
    default: {
      const type =
        field.kind === "money" || field.kind === "number"
          ? "number"
          : field.kind === "datetime"
            ? "datetime-local"
            : field.kind;
      return (
        <Input
          {...common}
          type={type}
          defaultValue={initial}
          placeholder={field.placeholder}
          min={field.min}
          max={field.max}
          step={field.kind === "money" ? "0.01" : field.kind === "number" ? "1" : undefined}
          inputMode={field.kind === "money" ? "decimal" : field.kind === "number" ? "numeric" : undefined}
          dir={["email", "tel", "money", "number"].includes(field.kind) ? "ltr" : undefined}
        />
      );
    }
  }
}

/**
 * A form in a dialog, described by plain data. JSON by default; `multipart` sends the FormData as is (uploads).
 * Field errors from the backend land under their field; anything else above the buttons.
 */
export function FormDialog({
  trigger,
  title,
  description,
  method = "POST",
  path,
  fields,
  fixed,
  submit,
  multipart = false,
  variant = "outline",
  go,
  wide = false,
  transform,
}: {
  trigger: string;
  title: string;
  description?: string;
  method?: Method;
  path: string;
  fields: FieldSpec[];
  fixed?: Record<string, unknown>;
  submit: string;
  multipart?: boolean;
  variant?: Variant;
  go?: string;
  wide?: boolean;
  /** Named reshaping the backend needs (server pages cannot pass functions). */
  transform?: "lines" | "hours" | "deliver" | "specs" | "campaign";
}) {
  const t = useTranslations("Staff.kit");
  const errorText = useStaffError();
  const { pending, refresh } = useRefresh();
  const router = useNextRouter();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [values, setValues] = useState<Record<string, string>>({});
  const formId = useId();

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setError(null);
    setFieldErrors({});
    try {
      let body: Record<string, unknown> | FormData;
      if (multipart) {
        body = new FormData();
        for (const field of fields) {
          const value = data.get(field.name);
          if (field.kind === "checkbox") body.set(field.sendAs ?? field.name, value === "on" ? "true" : "false");
          else if (value instanceof File ? value.size > 0 : value) body.set(field.sendAs ?? field.name, value as Blob | string);
        }
        for (const [key, value] of Object.entries(fixed ?? {})) body.set(key, String(value));
      } else {
        body = reshape(transform, bodyFrom(fields, data, fixed));
      }
      const result = await staffSend<{ id?: number; user_id?: number }>(method, path, body);
      setOpen(false);
      if (go) router.push(go.replace("{id}", String(result?.id ?? result?.user_id ?? "")));
      else refresh();
    } catch (failure) {
      if (isApiError(failure)) setFieldErrors(failure.fieldErrors());
      setError(errorText(failure));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={(next) => (setOpen(next), next ? (setError(null), setFieldErrors({})) : null)}>
      <DialogTrigger asChild>
        <Button size="sm" variant={variant}>
          {trigger}
        </Button>
      </DialogTrigger>
      <DialogContent closeLabel={t("close")} className={cn("max-h-[90dvh] overflow-y-auto", wide ? "max-w-3xl" : "max-w-xl")}>
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          {description ? <DialogDescription>{description}</DialogDescription> : <DialogDescription className="sr-only">{title}</DialogDescription>}
        </DialogHeader>
        <form id={formId} onSubmit={onSubmit} className="grid gap-4 sm:grid-cols-2" noValidate={false}>
          {fields.map((field) => (
            <Field
              key={field.name}
              name={field.name}
              label={field.kind === "checkbox" ? "" : `${field.label}${field.required ? " *" : ""}`}
              help={field.kind === "checkbox" ? undefined : field.help}
              error={fieldErrors[field.sendAs ?? field.name] ?? fieldErrors[field.name]}
              className={field.wide || field.kind === "textarea" || field.kind === "multi" ? "sm:col-span-2" : undefined}
            >
              <FieldControl
                field={field}
                error={fieldErrors[field.name]}
                values={values}
                setValue={(name, value) =>
                  setValues((current) => {
                    const next = { ...current, [name]: value };
                    for (const other of fields) if (other.dependsOn === name) next[other.name] = "";
                    return next;
                  })
                }
              />
            </Field>
          ))}
          {error ? (
            <p role="alert" className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive sm:col-span-2">
              {error}
            </p>
          ) : null}
          <div className="flex justify-end gap-2 sm:col-span-2">
            <Button type="button" variant="ghost" onClick={() => setOpen(false)}>
              {t("cancel")}
            </Button>
            <Button type="submit" variant="accent" loading={busy || pending}>
              {submit}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** Body reshaping for the few endpoints whose body is not flat. */
function reshape(kind: string | undefined, body: Record<string, unknown>): Record<string, unknown> {
  if (kind === "lines") {
    const { description, unit_price, quantity, line_kind, ...rest } = body;
    return { ...rest, lines: [{ kind: line_kind || "other", description_ar: description, description_en: description, unit_price, quantity: quantity ? String(quantity) : "1" }] };
  }
  if (kind === "hours") {
    const days = [0, 1, 2, 3, 4, 5, 6]
      .filter((day) => body[`open_${day}`] && body[`close_${day}`])
      .map((day) => ({ weekday: day, opens: body[`open_${day}`], closes: body[`close_${day}`] }));
    return { days };
  }
  if (kind === "deliver") {
    const checklist: Record<string, boolean> = {};
    for (const [key, value] of Object.entries(body)) if (typeof value === "boolean") checklist[key] = value;
    return { checklist };
  }
  if (kind === "campaign") {
    // Fields named rule_* make the campaign's first rule; empty optional rule fields are left out.
    const rule: Record<string, unknown> = {};
    const out: Record<string, unknown> = {};
    for (const [key, value] of Object.entries(body)) {
      if (key.startsWith("rule_")) {
        if (value !== "") rule[key.slice(5)] = value;
      } else out[key] = value;
    }
    return { ...out, rules: [rule] };
  }
  if (kind === "specs") {
    const out: Record<string, unknown> = {};
    for (const [key, value] of Object.entries(body)) if (value !== "") out[key] = value;
    return out;
  }
  return body;
}

/** Filters that live in the URL (the server page reads them), plus a text search. */
export function FilterBar({ filters }: { filters: FilterSpec[] }) {
  const t = useTranslations("Staff.kit");
  const router = useNextRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const [pending, start] = useTransition();
  const current = useMemo(() => new URLSearchParams(params.toString()), [params]);

  const apply = (name: string, value: string) => {
    const next = new URLSearchParams(current.toString());
    if (value) next.set(name, value);
    else next.delete(name);
    next.delete("page");
    const [, locale] = window.location.pathname.split("/");
    start(() => router.replace(`/${locale}${pathname}${next.size ? `?${next}` : ""}`, { scroll: false }));
  };

  return (
    <div className="flex flex-wrap items-end gap-3" aria-busy={pending || undefined}>
      {filters.map((filter) =>
        filter.kind === "search" ? (
          <form
            key={filter.name}
            role="search"
            className="relative min-w-56 flex-1"
            onSubmit={(event) => {
              event.preventDefault();
              apply(filter.name, String(new FormData(event.currentTarget).get(filter.name) ?? "").trim());
            }}
          >
            <label className="sr-only" htmlFor={`filter-${filter.name}`}>
              {filter.label}
            </label>
            <Search className="pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
            <Input id={`filter-${filter.name}`} name={filter.name} defaultValue={current.get(filter.name) ?? ""} placeholder={filter.label} className="ps-9" />
          </form>
        ) : (
          <label key={filter.name} className="grid gap-1 text-xs text-muted-foreground">
            {filter.label}
            {filter.kind === "date" ? (
              <Input type="date" value={current.get(filter.name) ?? ""} onChange={(event) => apply(filter.name, event.target.value)} className="h-10 w-auto" />
            ) : (
              <select value={current.get(filter.name) ?? ""} onChange={(event) => apply(filter.name, event.target.value)} className={cn(fieldBase, "h-10 w-auto min-w-36")}>
                <option value="">{t("all")}</option>
                {(filter.options ?? []).map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            )}
          </label>
        ),
      )}
      {filters.some((filter) => current.get(filter.name)) ? (
        <Button
          variant="ghost"
          size="sm"
          onClick={() => {
            const [, locale] = window.location.pathname.split("/");
            start(() => router.replace(`/${locale}${pathname}`, { scroll: false }));
          }}
        >
          {t("clear")}
        </Button>
      ) : null}
    </div>
  );
}
