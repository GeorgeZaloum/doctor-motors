"use client";

import { CheckCircle2, Download, FileSpreadsheet, Upload } from "lucide-react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useId, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { isApiError } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

import { staffSend } from "./kit";

type Kind = "models" | "vehicles";

interface Line {
  row: number;
  label?: string;
  message?: string;
}

interface Report {
  kind: Kind;
  rows: number;
  committed: boolean;
  created_count: number;
  existing_count: number;
  error_count: number;
  created: Line[];
  existing: Line[];
  errors: Line[];
}

/**
 * Importing a manufacturer's range or a stock list from Excel, CSV or XML, in three steps: choose what the file
 * holds (a template for each is offered), upload it for a preview - nothing is saved yet - then import. Rows already
 * in the catalog are never touched, so the same file can be sent again after the manufacturer adds models.
 */
export function ImportPanel({ canStock }: { canStock: boolean }) {
  const t = useTranslations("Staff.imp");
  const router = useRouter();
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [kind, setKind] = useState<Kind>("models");
  const [file, setFile] = useState<File | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [busy, setBusy] = useState<"preview" | "import" | null>(null);
  const [error, setError] = useState<string | null>(null);

  const send = async (commit: boolean) => {
    if (!file) return;
    setBusy(commit ? "import" : "preview");
    setError(null);
    const body = new FormData();
    body.set("kind", kind);
    body.set("file", file);
    body.set("commit", commit ? "true" : "false");
    try {
      setReport(await staffSend<Report>("POST", "/api/v1/catalog/manage/import/", body));
      if (commit) router.refresh();
    } catch (failure) {
      setError(isApiError(failure) ? failure.message : t("failed"));
    } finally {
      setBusy(null);
    }
  };

  const choose = (next: Kind) => {
    setKind(next);
    setReport(null);
    setError(null);
  };

  const kinds: Kind[] = canStock ? ["models", "vehicles"] : ["models"];

  return (
    <div className="grid gap-5">
      <div className="grid gap-3 sm:grid-cols-2" role="radiogroup" aria-label={t("what")}>
        {kinds.map((option) => (
          <button
            key={option}
            type="button"
            role="radio"
            aria-checked={kind === option}
            onClick={() => choose(option)}
            className={cn(
              "grid gap-1 rounded-xl border p-4 text-start transition-colors",
              kind === option ? "border-accent bg-accent/8" : "border-border hover:border-border-strong",
            )}
          >
            <span className="font-semibold">{t(`kinds.${option}.title`)}</span>
            <span className="text-sm text-muted-foreground">{t(`kinds.${option}.body`)}</span>
          </button>
        ))}
      </div>

      <div className="flex flex-wrap items-center gap-2 text-sm">
        <span className="text-muted-foreground">{t("template")}</span>
        {(["xlsx", "csv", "xml"] as const).map((type) => (
          <a
            key={type}
            href={`/api/v1/catalog/manage/import/template/?kind=${kind}&file_type=${type}`}
            className="inline-flex h-10 items-center gap-1.5 rounded-lg border border-border px-3 font-medium hover:border-border-strong hover:bg-surface-2"
          >
            <Download aria-hidden className="size-3.5" />
            {type === "xlsx" ? "Excel" : type.toUpperCase()}
          </a>
        ))}
      </div>

      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-dashed border-border-strong p-4">
        <FileSpreadsheet aria-hidden className="size-6 text-muted-foreground" />
        <label htmlFor={id} className="min-w-0 flex-1 text-sm">
          <span className="block font-medium">{file ? file.name : t("pick")}</span>
          <span className="text-muted-foreground">{t("formats")}</span>
        </label>
        <input
          ref={input}
          id={id}
          type="file"
          accept=".xlsx,.csv,.xml"
          className="sr-only"
          onChange={(event) => {
            setFile(event.target.files?.[0] ?? null);
            setReport(null);
            setError(null);
          }}
        />
        <Button variant="outline" size="sm" onClick={() => input.current?.click()}>
          <Upload aria-hidden />
          {t("choose")}
        </Button>
        <Button variant="accent" size="sm" disabled={!file} loading={busy === "preview"} onClick={() => void send(false)}>
          {t("preview")}
        </Button>
      </div>

      {error ? (
        <p role="alert" className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {error}
        </p>
      ) : null}

      {report ? (
        <div className="grid gap-4" aria-live="polite">
          {report.committed ? (
            <p className="flex items-center gap-2 rounded-lg bg-success/10 px-3 py-2 text-sm font-medium text-success">
              <CheckCircle2 aria-hidden className="size-4" />
              {t("done", { count: report.created_count })}
            </p>
          ) : null}
          <div className="grid grid-cols-3 gap-3">
            {(
              [
                ["created", report.created_count, "text-success"],
                ["existing", report.existing_count, "text-muted-foreground"],
                ["errors", report.error_count, "text-destructive"],
              ] as const
            ).map(([group, count, tone]) => (
              <div key={group} className="grid gap-0.5 rounded-xl border border-border p-3">
                <span className={cn("font-display text-2xl font-semibold tabular-nums", tone)}>{count}</span>
                <span className="text-xs text-muted-foreground">{t(`groups.${group}`)}</span>
              </div>
            ))}
          </div>
          {(["errors", "created", "existing"] as const).map((group) =>
            report[group].length ? (
              <details key={group} open={group !== "existing"} className="rounded-xl border border-border">
                <summary className="cursor-pointer px-4 py-3 text-sm font-semibold">
                  {t(`groups.${group}`)} ({report[`${group === "errors" ? "error" : group}_count` as "error_count"]})
                </summary>
                <ul className="max-h-64 divide-y divide-border overflow-y-auto border-t border-border text-sm">
                  {report[group].map((line, index) => (
                    <li key={`${line.row}-${index}`} className="flex gap-3 px-4 py-2">
                      <span className="w-14 shrink-0 text-muted-foreground tabular-nums">{t("row", { n: line.row })}</span>
                      <span className={group === "errors" ? "text-destructive" : undefined}>{line.label ?? line.message}</span>
                    </li>
                  ))}
                </ul>
              </details>
            ) : null,
          )}
          {!report.committed && report.created_count > 0 ? (
            <Button variant="accent" className="justify-self-start" loading={busy === "import"} onClick={() => void send(true)}>
              {t("confirm", { count: report.created_count })}
            </Button>
          ) : null}
          {!report.committed && report.created_count === 0 ? <p className="text-sm text-muted-foreground">{t("nothingNew")}</p> : null}
        </div>
      ) : null}
    </div>
  );
}
