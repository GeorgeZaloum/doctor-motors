"use client";

import { Camera, Check } from "lucide-react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useMemo, useState, useTransition } from "react";

import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";
import { isApiError } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

import { staffSend } from "./kit";

export interface CheckCategory {
  code: string;
  label: string;
  weight: number;
  items: { code: string; label: string; critical: boolean }[];
}

export interface CheckEntry {
  code: string;
  result: string;
  note: string;
  photo_url: string | null;
}

const RESULTS = ["pass", "attention", "fail", "na"] as const;
const TONE: Record<string, string> = {
  pass: "peer-checked:border-success peer-checked:bg-success/12 peer-checked:text-success",
  attention: "peer-checked:border-amber-500 peer-checked:bg-amber-500/12 peer-checked:text-amber-700 dark:peer-checked:text-amber-300",
  fail: "peer-checked:border-destructive peer-checked:bg-destructive/12 peer-checked:text-destructive",
  na: "peer-checked:border-border-strong peer-checked:bg-surface-2",
};

/**
 * The Doctor Check sheet: every item with OK / attention / fail / N/A and a note, saved in one go; a photo per item;
 * then "complete" with a summary (the backend scores it and issues the verify code).
 */
export function InspectionEditor({
  reportId,
  categories,
  entries,
  editable,
}: {
  reportId: number;
  categories: CheckCategory[];
  entries: CheckEntry[];
  editable: boolean;
}) {
  const t = useTranslations("Staff.insp");
  const tr = useTranslations("Staff.enums.result");
  const router = useRouter();
  const [refreshing, startRefresh] = useTransition();
  const initial = useMemo(() => Object.fromEntries(entries.map((e) => [e.code, e])), [entries]);
  const [values, setValues] = useState<Record<string, { result: string; note: string }>>(() =>
    Object.fromEntries(categories.flatMap((c) => c.items).map((item) => [item.code, { result: initial[item.code]?.result ?? "", note: initial[item.code]?.note ?? "" }])),
  );
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const done = Object.values(values).filter((v) => v.result).length;
  const total = Object.keys(values).length;

  const report = (failure: unknown) =>
    setMessage({ tone: "error", text: isApiError(failure) && failure.message ? failure.message : t("failed") });

  const save = async () => {
    setBusy("save");
    setMessage(null);
    try {
      const items = Object.entries(values)
        .filter(([, v]) => v.result)
        .map(([code, v]) => ({ code, result: v.result, note: v.note }));
      await staffSend("PUT", `/api/v1/catalog/inspections/${reportId}/items/`, { items });
      setMessage({ tone: "ok", text: t("saved") });
      startRefresh(() => router.refresh());
    } catch (failure) {
      report(failure);
    } finally {
      setBusy(null);
    }
  };

  const upload = async (code: string, file: File) => {
    setBusy(code);
    setMessage(null);
    try {
      const body = new FormData();
      body.set("code", code);
      body.set("image", file);
      await staffSend("POST", `/api/v1/catalog/inspections/${reportId}/photo/`, body);
      startRefresh(() => router.refresh());
    } catch (failure) {
      report(failure);
    } finally {
      setBusy(null);
    }
  };

  const complete = async (form: FormData) => {
    setBusy("complete");
    setMessage(null);
    try {
      await save();
      await staffSend("POST", `/api/v1/catalog/inspections/${reportId}/complete/`, {
        summary_ar: String(form.get("summary_ar") ?? ""),
        summary_en: String(form.get("summary_en") ?? ""),
      });
      startRefresh(() => router.refresh());
    } catch (failure) {
      report(failure);
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="grid gap-6">
      <div className="sticky top-16 z-30 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-surface/95 p-3 shadow-sm backdrop-blur">
        <div className="grid gap-1">
          <span className="text-sm font-semibold">{t("progress", { done, total })}</span>
          <span className="h-1.5 w-48 overflow-hidden rounded-full bg-surface-2">
            <span className="block h-full bg-accent transition-[width]" style={{ width: `${Math.round((done / Math.max(total, 1)) * 100)}%` }} />
          </span>
        </div>
        {editable ? (
          <span className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() =>
                setValues((current) => Object.fromEntries(Object.entries(current).map(([code, v]) => [code, v.result ? v : { ...v, result: "pass" }])))
              }
            >
              <Check aria-hidden /> {t("restOk")}
            </Button>
            <Button size="sm" variant="accent" loading={busy === "save" || refreshing} onClick={save}>
              {t("save")}
            </Button>
          </span>
        ) : null}
      </div>
      {message ? (
        <p role={message.tone === "error" ? "alert" : "status"} className={cn("rounded-lg px-4 py-2 text-sm", message.tone === "error" ? "bg-destructive/10 text-destructive" : "bg-success/10 text-success")}>
          {message.text}
        </p>
      ) : null}

      {categories.map((category) => (
        <section key={category.code} className="grid gap-3 rounded-2xl border border-border bg-surface p-4 shadow-sm sm:p-5">
          <h2 className="flex items-center justify-between font-display text-lg font-semibold">
            {category.label}
            <span className="text-xs font-normal text-muted-foreground">{t("weight", { weight: category.weight })}</span>
          </h2>
          <ul className="divide-y divide-border">
            {category.items.map((item) => {
              const value = values[item.code];
              const photo = initial[item.code]?.photo_url;
              return (
                <li key={item.code} className="grid gap-2 py-3 md:grid-cols-[minmax(0,1fr)_auto] md:items-center">
                  <div className="grid gap-1">
                    <span className="text-sm font-medium">
                      {item.label}
                      {item.critical ? <span className="ms-2 rounded bg-destructive/10 px-1.5 py-0.5 text-[0.65rem] font-semibold text-destructive">{t("critical")}</span> : null}
                    </span>
                    {editable ? (
                      <Input
                        value={value.note}
                        onChange={(event) => setValues((current) => ({ ...current, [item.code]: { ...current[item.code], note: event.target.value } }))}
                        placeholder={t("note")}
                        aria-label={`${t("note")}: ${item.label}`}
                        className="h-9"
                      />
                    ) : value.note ? (
                      <span className="text-xs text-muted-foreground">{value.note}</span>
                    ) : null}
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <fieldset className="flex gap-1" disabled={!editable}>
                      <legend className="sr-only">{item.label}</legend>
                      {RESULTS.map((result) => (
                        <label key={result} className="cursor-pointer">
                          <input
                            type="radio"
                            className="peer sr-only"
                            name={`r-${item.code}`}
                            value={result}
                            checked={value.result === result}
                            onChange={() => setValues((current) => ({ ...current, [item.code]: { ...current[item.code], result } }))}
                          />
                          <span className={cn("inline-flex h-9 items-center rounded-md border border-border px-2.5 text-xs font-medium text-muted-foreground peer-focus-visible:outline-2 peer-focus-visible:outline-ring", TONE[result])}>
                            {tr(result)}
                          </span>
                        </label>
                      ))}
                    </fieldset>
                    {photo ? (
                      <a href={photo} target="_blank" rel="noreferrer" className="size-9 overflow-hidden rounded-md border border-border">
                        {/* eslint-disable-next-line @next/next/no-img-element -- backend media */}
                        <img src={photo} alt={t("photoOf", { item: item.label })} className="size-full object-cover" />
                      </a>
                    ) : null}
                    {editable ? (
                      <label className={cn("grid size-9 cursor-pointer place-items-center rounded-md border border-border hover:bg-surface-2", busy === item.code && "animate-pulse")}>
                        <Camera className="size-4" aria-hidden />
                        <span className="sr-only">{t("addPhoto", { item: item.label })}</span>
                        <input
                          type="file"
                          accept="image/jpeg,image/png,image/webp"
                          className="sr-only"
                          onChange={(event) => {
                            const file = event.target.files?.[0];
                            if (file) void upload(item.code, file);
                            event.target.value = "";
                          }}
                        />
                      </label>
                    ) : null}
                  </div>
                </li>
              );
            })}
          </ul>
        </section>
      ))}

      {editable ? (
        <form
          action={(form) => void complete(form)}
          className="grid gap-4 rounded-2xl border border-accent/30 bg-accent/5 p-5"
        >
          <h2 className="font-display text-lg font-semibold">{t("complete")}</h2>
          <p className="text-sm text-muted-foreground">{t("completeHelp")}</p>
          <div className="grid gap-4 md:grid-cols-2">
            <label className="grid gap-1 text-sm">
              {t("summaryAr")}
              <Textarea name="summary_ar" dir="rtl" />
            </label>
            <label className="grid gap-1 text-sm">
              {t("summaryEn")}
              <Textarea name="summary_en" dir="ltr" />
            </label>
          </div>
          <Button type="submit" variant="accent" loading={busy === "complete"} disabled={done < total} className="justify-self-start">
            {t("completeButton")}
          </Button>
          {done < total ? <p className="text-xs text-muted-foreground">{t("completeNeedsAll", { left: total - done })}</p> : null}
        </form>
      ) : null}
    </div>
  );
}
