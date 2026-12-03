"use client";

import { BadgeCheck, Download, FileUp, KeyRound, Save, Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { type FormEvent, useRef, useState } from "react";

import { authPost } from "@/components/auth/auth-client";
import { FormAlert, PasswordInput } from "@/components/auth/parts";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input, Textarea } from "@/components/ui/input";
import { api } from "@/lib/api/browser";
import { unwrap } from "@/lib/api/envelope";
import { ApiError, isApiError } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

import { useAction } from "./use-action";

const card = "grid gap-5 rounded-2xl border border-border bg-surface p-5 shadow-sm sm:p-7";
const select =
  "h-11 w-full rounded-md border border-border-strong bg-surface px-3 text-sm text-foreground shadow-sm focus-visible:border-ring focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-ring/25";

function useSaved() {
  const [saved, setSaved] = useState(false);
  return { saved, mark: () => setSaved(true), reset: () => setSaved(false) };
}

const text = (form: FormData, key: string) => String(form.get(key) ?? "").trim();

export interface PersonalValues {
  full_name: string;
  phone: string;
  preferred_language: "ar" | "en";
  email: string;
}

export function PersonalForm({ initial }: { initial: PersonalValues }) {
  const t = useTranslations("Profile");
  const { run, busy, error } = useAction();
  const saved = useSaved();

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    saved.reset();
    const form = new FormData(event.currentTarget);
    const done = await run(() =>
      authPost("/api/auth/me", {
        full_name: text(form, "full_name"),
        phone: text(form, "phone"),
        preferred_language: text(form, "preferred_language"),
      }),
    );
    if (done) saved.mark();
  };

  return (
    <form onSubmit={(event) => void submit(event)} className={card} onChange={saved.reset}>
      <div className="grid gap-1">
        <h2 className="font-display text-xl font-semibold">{t("personal.title")}</h2>
        <p className="text-sm text-muted-foreground">{t("personal.subtitle")}</p>
      </div>
      {error ? <FormAlert tone="error">{error}</FormAlert> : null}
      {saved.saved ? <FormAlert tone="success">{t("saved")}</FormAlert> : null}
      <div className="grid gap-5 sm:grid-cols-2">
        <Field name="full_name" label={t("personal.fullName")}>
          <Input id="full_name" name="full_name" defaultValue={initial.full_name} required minLength={2} maxLength={150} autoComplete="name" />
        </Field>
        <Field name="email" label={t("personal.email")} help={t("personal.emailHelp")}>
          <Input id="email" defaultValue={initial.email} disabled dir="ltr" className="text-start" />
        </Field>
        <Field name="phone" label={t("personal.phone")}>
          <Input id="phone" name="phone" type="tel" defaultValue={initial.phone} maxLength={32} dir="ltr" className="text-start" autoComplete="tel" />
        </Field>
        <Field name="preferred_language" label={t("personal.language")}>
          <select id="preferred_language" name="preferred_language" defaultValue={initial.preferred_language} className={select}>
            <option value="ar">العربية</option>
            <option value="en">English</option>
          </select>
        </Field>
      </div>
      <SaveButton busy={busy} label={t("save")} />
    </form>
  );
}

export interface LicenseValues {
  national_id?: string;
  date_of_birth?: string | null;
  city?: string;
  address?: string;
  driving_license_number?: string;
  driving_license_expiry?: string | null;
  license_verified: boolean;
}

export function LicenseForm({ initial }: { initial: LicenseValues }) {
  const t = useTranslations("Profile");
  const { run, busy, error } = useAction();
  const saved = useSaved();

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    saved.reset();
    const form = new FormData(event.currentTarget);
    const optionalDate = (key: string) => text(form, key) || null;
    const done = await run(async () =>
      unwrap(
        await api.PATCH("/api/v1/customers/me/profile/", {
          body: {
            national_id: text(form, "national_id"),
            date_of_birth: optionalDate("date_of_birth"),
            city: text(form, "city"),
            address: text(form, "address"),
            driving_license_number: text(form, "driving_license_number"),
            driving_license_expiry: optionalDate("driving_license_expiry"),
          },
        }),
      ),
    );
    if (done) saved.mark();
  };

  return (
    <form onSubmit={(event) => void submit(event)} className={card} onChange={saved.reset}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="grid gap-1">
          <h2 className="font-display text-xl font-semibold">{t("license.title")}</h2>
          <p className="text-sm text-muted-foreground">{t("license.subtitle")}</p>
        </div>
        <span
          className={cn(
            "inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold",
            initial.license_verified ? "border-success/30 bg-success/10 text-success" : "border-border text-muted-foreground",
          )}
        >
          {initial.license_verified ? <BadgeCheck className="size-3.5" aria-hidden /> : null}
          {initial.license_verified ? t("license.verified") : t("license.notVerified")}
        </span>
      </div>
      {error ? <FormAlert tone="error">{error}</FormAlert> : null}
      {saved.saved ? <FormAlert tone="success">{t("saved")}</FormAlert> : null}
      <div className="grid gap-5 sm:grid-cols-2">
        <Field name="national_id" label={t("license.nationalId")}>
          <Input id="national_id" name="national_id" defaultValue={initial.national_id ?? ""} maxLength={32} dir="ltr" className="text-start" />
        </Field>
        <Field name="date_of_birth" label={t("license.birth")}>
          <Input id="date_of_birth" name="date_of_birth" type="date" defaultValue={initial.date_of_birth ?? ""} dir="ltr" className="text-start" />
        </Field>
        <Field name="driving_license_number" label={t("license.number")}>
          <Input
            id="driving_license_number"
            name="driving_license_number"
            defaultValue={initial.driving_license_number ?? ""}
            maxLength={40}
            dir="ltr"
            className="text-start"
          />
        </Field>
        <Field name="driving_license_expiry" label={t("license.expiry")}>
          <Input
            id="driving_license_expiry"
            name="driving_license_expiry"
            type="date"
            defaultValue={initial.driving_license_expiry ?? ""}
            dir="ltr"
            className="text-start"
          />
        </Field>
        <Field name="city" label={t("license.city")}>
          <Input id="city" name="city" defaultValue={initial.city ?? ""} maxLength={80} autoComplete="address-level2" />
        </Field>
        <Field name="address" label={t("license.address")} className="sm:col-span-2">
          <Textarea id="address" name="address" defaultValue={initial.address ?? ""} maxLength={250} autoComplete="street-address" />
        </Field>
      </div>
      <SaveButton busy={busy} label={t("save")} />
    </form>
  );
}

export interface DocumentRow {
  id: number;
  kind: "national_id" | "driving_license" | "passport";
  created_at: string;
  added: string;
}

const MAX_UPLOAD = 8 * 1024 * 1024;

export function DocumentsPanel({ documents }: { documents: DocumentRow[] }) {
  const t = useTranslations("Profile");
  const { run, busy, error } = useAction();
  const fileRef = useRef<HTMLInputElement>(null);
  const [kind, setKind] = useState<DocumentRow["kind"]>("driving_license");
  const [localError, setLocalError] = useState<string | null>(null);

  const upload = async (file: File | undefined) => {
    setLocalError(null);
    if (!file) return;
    if (file.size > MAX_UPLOAD) {
      setLocalError(t("documents.tooBig"));
      return;
    }
    const body = new FormData();
    body.set("kind", kind);
    body.set("file", file);
    await run(async () => {
      const response = await fetch("/api/v1/customers/me/documents/", { method: "POST", body, credentials: "same-origin" });
      const payload = (await response.json().catch(() => null)) as { error?: { code?: string; message?: string } } | null;
      if (!response.ok) {
        throw new ApiError({ status: response.status, code: payload?.error?.code ?? "error", message: payload?.error?.message ?? "" });
      }
    });
    if (fileRef.current) fileRef.current.value = "";
  };

  const remove = (id: number) =>
    run(async () => unwrap(await api.DELETE("/api/v1/customers/me/documents/{document_id}/", { params: { path: { document_id: id } } })));

  const shownError = localError ?? error;
  return (
    <section className={card} aria-labelledby="documents-title">
      <div className="grid gap-1">
        <h2 id="documents-title" className="font-display text-xl font-semibold">
          {t("documents.title")}
        </h2>
        <p className="text-sm text-muted-foreground">{t("documents.subtitle")}</p>
      </div>
      {shownError ? <FormAlert tone="error">{shownError}</FormAlert> : null}

      {documents.length ? (
        <ul className="grid gap-2">
          {documents.map((doc) => (
            <li key={doc.id} className="flex flex-wrap items-center gap-3 rounded-xl border border-border px-4 py-3">
              <span className="font-medium">{t(`documents.kinds.${doc.kind}`)}</span>
              <span className="text-sm text-muted-foreground">{doc.added}</span>
              <span className="ms-auto flex gap-1">
                <a
                  href={`/api/v1/customers/me/documents/${doc.id}/file/`}
                  className="grid size-10 place-items-center rounded-full text-muted-foreground hover:bg-surface-2 hover:text-foreground"
                  aria-label={t("documents.download")}
                >
                  <Download className="size-4" aria-hidden />
                </a>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => {
                    if (window.confirm(t("documents.confirmDelete"))) void remove(doc.id);
                  }}
                  className="grid size-10 place-items-center rounded-full text-muted-foreground hover:bg-destructive/10 hover:text-destructive"
                  aria-label={t("documents.delete")}
                >
                  <Trash2 className="size-4" aria-hidden />
                </button>
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-muted-foreground">{t("documents.empty")}</p>
      )}

      <div className="flex flex-wrap items-end gap-3">
        <Field name="doc-kind" label={t("documents.kind")} className="min-w-48 flex-1">
          <select id="doc-kind" value={kind} onChange={(event) => setKind(event.target.value as DocumentRow["kind"])} className={select}>
            {(["driving_license", "national_id", "passport"] as const).map((value) => (
              <option key={value} value={value}>
                {t(`documents.kinds.${value}`)}
              </option>
            ))}
          </select>
        </Field>
        <input
          ref={fileRef}
          type="file"
          accept="image/jpeg,image/png,image/webp,application/pdf"
          className="sr-only"
          id="doc-file"
          onChange={(event) => void upload(event.target.files?.[0])}
        />
        <Button type="button" variant="outline" loading={busy} onClick={() => fileRef.current?.click()} >
          {busy ? null : <FileUp aria-hidden />}
          {t("documents.upload")}
        </Button>
      </div>
      <p className="text-xs text-muted-foreground">{t("documents.hint")}</p>
    </section>
  );
}

export function NotificationPrefs({ initial }: { initial: { email: boolean; whatsapp: boolean } }) {
  const t = useTranslations("Profile");
  const { run, error } = useAction();
  const [prefs, setPrefs] = useState(initial);

  const toggle = async (key: "email" | "whatsapp") => {
    const next = { ...prefs, [key]: !prefs[key] };
    setPrefs(next);
    const done = await run(async () => unwrap(await api.PATCH("/api/v1/notifications/preferences/", { body: { [key]: next[key] } })), {
      refresh: false,
    });
    if (done === undefined) setPrefs(prefs);
  };

  return (
    <section className={card} aria-labelledby="prefs-title">
      <div className="grid gap-1">
        <h2 id="prefs-title" className="font-display text-xl font-semibold">
          {t("prefs.title")}
        </h2>
        <p className="text-sm text-muted-foreground">{t("prefs.subtitle")}</p>
      </div>
      {error ? <FormAlert tone="error">{error}</FormAlert> : null}
      <div className="grid gap-2">
        {(["email", "whatsapp"] as const).map((key) => (
          <label key={key} className="flex min-h-12 cursor-pointer items-center justify-between gap-4 rounded-xl border border-border px-4">
            <span className="font-medium">{t(`prefs.${key}`)}</span>
            <input
              type="checkbox"
              role="switch"
              checked={prefs[key]}
              onChange={() => void toggle(key)}
              className="size-5 accent-[var(--color-accent)]"
            />
          </label>
        ))}
      </div>
    </section>
  );
}

export function PasswordForm() {
  const t = useTranslations("Profile");
  const tAuth = useTranslations("Auth");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ tone: "error" | "success"; text: string } | null>(null);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    const current = String(form.get("current_password") ?? "");
    const next = String(form.get("new_password") ?? "");
    if (next.length < 10) return setMessage({ tone: "error", text: tAuth("errors.passwordShort") });
    if (next !== String(form.get("confirm_password") ?? "")) return setMessage({ tone: "error", text: tAuth("errors.passwordMismatch") });
    setBusy(true);
    setMessage(null);
    try {
      await authPost("/api/auth/password", { current_password: current, new_password: next });
      formElement.reset();
      setMessage({ tone: "success", text: t("password.done") });
    } catch (failure) {
      const weak = isApiError(failure) && Array.isArray(failure.details);
      const wrong = isApiError(failure) && failure.code === "wrong_password";
      setMessage({
        tone: "error",
        text: wrong ? t("password.wrong") : weak ? tAuth("errors.passwordWeak") : tAuth("errors.generic"),
      });
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={(event) => void submit(event)} className={card}>
      <div className="grid gap-1">
        <h2 className="font-display text-xl font-semibold">{t("password.title")}</h2>
        <p className="text-sm text-muted-foreground">{t("password.subtitle")}</p>
      </div>
      {message ? <FormAlert tone={message.tone}>{message.text}</FormAlert> : null}
      <div className="grid gap-5 sm:grid-cols-3">
        <Field name="current_password" label={t("password.current")}>
          <PasswordInput id="current_password" name="current_password" autoComplete="current-password" required />
        </Field>
        <Field name="new_password" label={t("password.new")}>
          <PasswordInput id="new_password" name="new_password" autoComplete="new-password" required />
        </Field>
        <Field name="confirm_password" label={t("password.confirm")}>
          <PasswordInput id="confirm_password" name="confirm_password" autoComplete="new-password" required />
        </Field>
      </div>
      <Button type="submit" variant="outline" loading={busy} className="w-fit ">
        {busy ? null : <KeyRound aria-hidden />}
        {t("password.submit")}
      </Button>
    </form>
  );
}

function SaveButton({ busy, label }: { busy: boolean; label: string }) {
  return (
    <Button type="submit" variant="accent" loading={busy} className="w-fit ">
      {busy ? null : <Save aria-hidden />}
      {label}
    </Button>
  );
}
