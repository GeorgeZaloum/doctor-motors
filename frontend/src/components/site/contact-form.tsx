"use client";

import { Send } from "lucide-react";
import { useTranslations } from "next-intl";
import { type FormEvent, useState } from "react";

import { FormAlert } from "@/components/auth/parts";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input, Textarea } from "@/components/ui/input";
import { useErrorText } from "@/lib/api/error-text";
import { ApiError } from "@/lib/api/errors";

const select =
  "h-11 w-full rounded-md border border-border-strong bg-surface px-3 text-sm text-foreground shadow-sm focus-visible:border-ring focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-ring/25";

/** The website contact form: becomes a lead for the chosen branch's sales team. */
export function ContactForm({ branches }: { branches: { id: number; name: string }[] }) {
  const t = useTranslations("Branches.contact");
  const errorText = useErrorText();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sent, setSent] = useState(false);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    const text = (key: string) => String(form.get(key) ?? "").trim();
    setBusy(true);
    setError(null);
    try {
      const response = await fetch("/api/public/contact", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "same-origin",
        body: JSON.stringify({
          branch_id: Number(text("branch_id")),
          full_name: text("full_name"),
          phone: text("phone"),
          email: text("email") || undefined,
          message: text("message"),
        }),
      });
      if (!response.ok) {
        const payload = (await response.json().catch(() => null)) as { error?: { code?: string; message?: string } } | null;
        throw new ApiError({ status: response.status, code: payload?.error?.code ?? "error", message: payload?.error?.message ?? "" });
      }
      formElement.reset();
      setSent(true);
    } catch (failure) {
      setError(errorText(failure));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={(event) => void submit(event)} className="grid gap-5 sm:grid-cols-2" onChange={() => setSent(false)}>
      {sent ? (
        <div className="sm:col-span-2">
          <FormAlert tone="success">{t("sent")}</FormAlert>
        </div>
      ) : null}
      {error ? (
        <div className="sm:col-span-2">
          <FormAlert tone="error">{error}</FormAlert>
        </div>
      ) : null}
      <Field name="full_name" label={t("name")}>
        <Input id="full_name" name="full_name" required minLength={2} maxLength={150} autoComplete="name" />
      </Field>
      <Field name="phone" label={t("phone")}>
        <Input id="phone" name="phone" type="tel" required maxLength={32} autoComplete="tel" dir="ltr" className="text-start" />
      </Field>
      <Field name="email" label={t("email")} optionalLabel={t("optional")}>
        <Input id="email" name="email" type="email" maxLength={254} autoComplete="email" dir="ltr" className="text-start" />
      </Field>
      <Field name="branch_id" label={t("branch")}>
        <select id="branch_id" name="branch_id" required className={select}>
          {branches.map((b) => (
            <option key={b.id} value={b.id}>
              {b.name}
            </option>
          ))}
        </select>
      </Field>
      <Field name="message" label={t("message")} className="sm:col-span-2">
        <Textarea id="message" name="message" required maxLength={1000} />
      </Field>
      <Button type="submit" variant="accent" size="lg" loading={busy} className="w-fit ">
        {busy ? null : <Send aria-hidden className="rtl:-scale-x-100" />}
        {t("submit")}
      </Button>
    </form>
  );
}
