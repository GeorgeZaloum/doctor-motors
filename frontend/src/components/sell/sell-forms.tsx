"use client";

import { ArrowRight, Calculator, Camera, CircleCheck, ImagePlus, Send } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { type FormEvent, useEffect, useRef, useState } from "react";

import { FormAlert } from "@/components/auth/parts";
import { Button, buttonVariants } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input, Textarea } from "@/components/ui/input";
import { Link, useRouter } from "@/i18n/navigation";
import { api } from "@/lib/api/browser";
import { unwrap } from "@/lib/api/envelope";
import { useErrorText } from "@/lib/api/error-text";
import { ApiError } from "@/lib/api/errors";
import { useFormatters } from "@/lib/format";
import { cn } from "@/lib/utils";

export interface Option {
  value: string;
  label: string;
}
export interface MakeOption {
  id: number;
  name: string;
}

const select =
  "h-11 w-full rounded-md border border-border-strong bg-surface px-3 text-sm text-foreground shadow-sm focus-visible:border-ring focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-ring/25 disabled:opacity-60";
const CONDITIONS = ["excellent", "good", "fair", "poor"] as const;
const THIS_YEAR = new Date().getFullYear();
const YEARS = Array.from({ length: 30 }, (_, index) => THIS_YEAR + 1 - index);

async function publicPost<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`/api/public/${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    credentials: "same-origin",
  });
  const payload = (await response.json().catch(() => null)) as { data?: T; error?: { code?: string; message?: string; details?: unknown } } | null;
  if (!response.ok) {
    throw new ApiError({ status: response.status, code: payload?.error?.code ?? "error", message: payload?.error?.message ?? "", details: payload?.error?.details });
  }
  return payload?.data as T;
}

/** The models of the chosen make, loaded on demand (public, cached by the server). */
function useModels(makeId: string) {
  const locale = useLocale();
  const [state, setState] = useState<{ makeId: string; models: Option[] }>({ makeId: "", models: [] });
  useEffect(() => {
    if (!makeId) return;
    let alive = true;
    void fetch(`/api/public/models/${makeId}/list`)
      .then((response) => response.json())
      .then((body: { data?: { id: number; name_ar: string; name_en: string }[] }) => {
        if (alive) setState({ makeId, models: (body.data ?? []).map((m) => ({ value: String(m.id), label: locale === "ar" ? m.name_ar : m.name_en })) });
      })
      .catch(() => alive && setState({ makeId, models: [] }));
    return () => {
      alive = false;
    };
  }, [makeId, locale]);
  return state.makeId === makeId ? state.models : [];
}

function MakeModel({
  makes,
  make,
  model,
  onMake,
  onModel,
}: {
  makes: MakeOption[];
  make: string;
  model: string;
  onMake: (value: string) => void;
  onModel: (value: string) => void;
}) {
  const t = useTranslations("Sell.fields");
  const models = useModels(make);
  return (
    <>
      <Field name="make" label={t("make")}>
        <select id="make" required value={make} onChange={(event) => onMake(event.target.value)} className={select}>
          <option value="">{t("choose")}</option>
          {makes.map((m) => (
            <option key={m.id} value={m.id}>
              {m.name}
            </option>
          ))}
        </select>
      </Field>
      <Field name="model" label={t("model")}>
        <select id="model" required value={model} disabled={!make} onChange={(event) => onModel(event.target.value)} className={select}>
          <option value="">{t("choose")}</option>
          {models.map((m) => (
            <option key={m.value} value={m.value}>
              {m.label}
            </option>
          ))}
        </select>
      </Field>
    </>
  );
}

function ConditionChips({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const t = useTranslations("Sell");
  return (
    <fieldset className="grid gap-2 sm:col-span-2">
      <legend className="mb-2 text-sm font-medium">{t("fields.condition")}</legend>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {CONDITIONS.map((c) => (
          <label
            key={c}
            className="grid cursor-pointer gap-0.5 rounded-xl border border-border px-3 py-2.5 text-sm transition-colors has-[:checked]:border-accent has-[:checked]:bg-accent/10"
          >
            <input type="radio" name="self_condition" value={c} checked={value === c} onChange={() => onChange(c)} className="sr-only" />
            <span className="font-semibold">{t(`conditions.${c}.label`)}</span>
            <span className="text-xs text-muted-foreground">{t(`conditions.${c}.hint`)}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

/** Public instant estimate: a price range from our valuation tables, then the way to a binding offer. */
export function EstimateForm({ makes, accidents }: { makes: MakeOption[]; accidents: Option[] }) {
  const t = useTranslations("Sell");
  const { money } = useFormatters();
  const errorText = useErrorText();
  const [make, setMake] = useState("");
  const [model, setModel] = useState("");
  const [year, setYear] = useState(String(THIS_YEAR - 4));
  const [mileage, setMileage] = useState("");
  const [condition, setCondition] = useState("good");
  const [accident, setAccident] = useState("none");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<{ low: string | null; high: string | null } | null>(null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      setResult(
        await publicPost<{ low: string | null; high: string | null }>("estimate", {
          make_id: Number(make),
          model_id: Number(model),
          year: Number(year),
          mileage_km: Number(mileage),
          self_condition: condition,
          accident_history: accident,
        }),
      );
    } catch (failure) {
      setError(errorText(failure));
    } finally {
      setBusy(false);
    }
  };

  const next = new URLSearchParams({ make, model, year, mileage, condition, accident });

  return (
    <div className="grid gap-6">
      <form onSubmit={(event) => void submit(event)} className="grid gap-5 sm:grid-cols-2" onChange={() => setResult(null)}>
        <MakeModel makes={makes} make={make} model={model} onMake={(value) => (setMake(value), setModel(""), setResult(null))} onModel={(value) => (setModel(value), setResult(null))} />
        <Field name="year" label={t("fields.year")}>
          <select id="year" value={year} onChange={(event) => setYear(event.target.value)} className={select}>
            {YEARS.map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>
        </Field>
        <Field name="mileage" label={t("fields.mileage")}>
          <Input id="mileage" type="number" inputMode="numeric" min={0} max={2000000} required value={mileage} onChange={(event) => setMileage(event.target.value)} dir="ltr" className="text-start" />
        </Field>
        <ConditionChips value={condition} onChange={(value) => (setCondition(value), setResult(null))} />
        <Field name="accident" label={t("fields.accident")} className="sm:col-span-2">
          <select id="accident" value={accident} onChange={(event) => setAccident(event.target.value)} className={select}>
            {accidents.map((a) => (
              <option key={a.value} value={a.value}>
                {a.label}
              </option>
            ))}
          </select>
        </Field>
        <Button type="submit" variant="accent" size="lg" loading={busy} disabled={!make || !model || !mileage} className="sm:col-span-2">
          {busy ? null : <Calculator aria-hidden />}
          {t("estimate.submit")}
        </Button>
      </form>
      {error ? <FormAlert tone="error">{error}</FormAlert> : null}
      {result ? (
        <div className="grid gap-4 rounded-2xl border border-accent/30 bg-accent/8 p-6" aria-live="polite">
          {result.low && result.high ? (
            <>
              <p className="text-sm text-muted-foreground">{t("estimate.range")}</p>
              <p className="font-display text-3xl font-semibold sm:text-4xl" dir="ltr">
                {money(result.low, "USD")} – {money(result.high, "USD")}
              </p>
              <p className="text-sm text-muted-foreground">{t("estimate.note")}</p>
            </>
          ) : (
            <p>{t("estimate.noBase")}</p>
          )}
          <Link href={`/sell/request?${next}`} className={buttonVariants({ variant: "accent", size: "lg", className: "w-fit " })}>
            {t("estimate.offer")}
            <ArrowRight aria-hidden className="rtl:-scale-x-100" />
          </Link>
        </div>
      ) : null}
    </div>
  );
}

/** The full sell / trade-in request (signed in), then photos of the car. */
export function RequestForm({
  makes,
  branches,
  fuels,
  gearboxes,
  accidents,
  specs,
  initial,
}: {
  makes: MakeOption[];
  branches: Option[];
  fuels: Option[];
  gearboxes: Option[];
  accidents: Option[];
  specs: Option[];
  initial: Record<string, string>;
}) {
  const t = useTranslations("Sell");
  const errorText = useErrorText();
  const [make, setMake] = useState(initial.make ?? "");
  const [model, setModel] = useState(initial.model ?? "");
  const [condition, setCondition] = useState(initial.condition ?? "good");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<number | null>(null);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (key: string) => String(form.get(key) ?? "").trim();
    setBusy(true);
    setError(null);
    try {
      const request = unwrap(
        await api.POST("/api/v1/acquisitions/me/requests/", {
          body: {
            purpose: text("purpose") as "sell" | "trade_in",
            branch_id: Number(text("branch_id")),
            make_id: Number(make),
            model_id: Number(model),
            trim: text("trim"),
            year: Number(text("year")),
            mileage_km: Number(text("mileage_km")),
            fuel_type: text("fuel_type"),
            transmission: text("transmission"),
            exterior_color: text("exterior_color"),
            self_condition: condition as "excellent" | "good" | "fair" | "poor",
            accident_history: text("accident_history"),
            regional_spec: text("regional_spec"),
            asking_price: text("asking_price") || null,
            notes: text("notes"),
          },
        }),
      );
      setCreated(request.id);
    } catch (failure) {
      setError(errorText(failure));
    } finally {
      setBusy(false);
    }
  };

  if (created) return <PhotoStep requestId={created} />;

  return (
    <form onSubmit={(event) => void submit(event)} className="grid gap-8">
      <fieldset className="grid gap-3">
        <legend className="mb-3 font-display text-xl font-semibold">{t("request.purposeTitle")}</legend>
        <div className="grid gap-3 sm:grid-cols-2">
          {(["sell", "trade_in"] as const).map((purpose) => (
            <label
              key={purpose}
              className="grid cursor-pointer gap-1 rounded-2xl border border-border p-4 transition-colors has-[:checked]:border-accent has-[:checked]:bg-accent/10"
            >
              <span className="flex items-center gap-2 font-semibold">
                <input type="radio" name="purpose" value={purpose} defaultChecked={purpose === (initial.purpose === "trade_in" ? "trade_in" : "sell")} className="size-4 accent-[var(--color-accent)]" />
                {t(`request.purpose.${purpose}`)}
              </span>
              <span className="ps-6 text-sm text-muted-foreground">{t(`request.purposeHint.${purpose}`)}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <section className="grid gap-5 rounded-2xl border border-border bg-surface p-5 sm:grid-cols-2 sm:p-7">
        <h2 className="font-display text-xl font-semibold sm:col-span-2">{t("request.carTitle")}</h2>
        <MakeModel makes={makes} make={make} model={model} onMake={(value) => (setMake(value), setModel(""))} onModel={setModel} />
        <Field name="trim" label={t("fields.trim")} optionalLabel={t("fields.optional")}>
          <Input id="trim" name="trim" maxLength={60} />
        </Field>
        <Field name="year" label={t("fields.year")}>
          <select id="year" name="year" defaultValue={initial.year ?? String(THIS_YEAR - 4)} className={select}>
            {YEARS.map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>
        </Field>
        <Field name="mileage_km" label={t("fields.mileage")}>
          <Input id="mileage_km" name="mileage_km" type="number" inputMode="numeric" min={0} max={2000000} required defaultValue={initial.mileage ?? ""} dir="ltr" className="text-start" />
        </Field>
        <Field name="fuel_type" label={t("fields.fuel")}>
          <select id="fuel_type" name="fuel_type" required defaultValue="petrol" className={select}>
            {fuels.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </Field>
        <Field name="transmission" label={t("fields.gearbox")}>
          <select id="transmission" name="transmission" required defaultValue="automatic" className={select}>
            {gearboxes.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </Field>
        <Field name="exterior_color" label={t("fields.color")} optionalLabel={t("fields.optional")}>
          <Input id="exterior_color" name="exterior_color" maxLength={40} />
        </Field>
        <Field name="regional_spec" label={t("fields.spec")} optionalLabel={t("fields.optional")}>
          <select id="regional_spec" name="regional_spec" defaultValue="" className={select}>
            <option value="">{t("fields.choose")}</option>
            {specs.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </Field>
        <ConditionChips value={condition} onChange={setCondition} />
        <Field name="accident_history" label={t("fields.accident")}>
          <select id="accident_history" name="accident_history" defaultValue={initial.accident ?? "none"} className={select}>
            {accidents.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </Field>
        <Field name="asking_price" label={t("fields.asking")} optionalLabel={t("fields.optional")}>
          <Input id="asking_price" name="asking_price" type="number" inputMode="decimal" min={0} step="0.01" dir="ltr" className="text-start" />
        </Field>
        <Field name="notes" label={t("fields.notes")} optionalLabel={t("fields.optional")} className="sm:col-span-2">
          <Textarea id="notes" name="notes" maxLength={1000} />
        </Field>
      </section>

      <section className="grid gap-4 rounded-2xl border border-border bg-surface p-5 sm:p-7">
        <h2 className="font-display text-xl font-semibold">{t("request.branchTitle")}</h2>
        <Field name="branch_id" label={t("fields.branch")} help={t("request.branchHint")}>
          <select id="branch_id" name="branch_id" required className={select}>
            {branches.map((b) => (
              <option key={b.value} value={b.value}>
                {b.label}
              </option>
            ))}
          </select>
        </Field>
      </section>

      {error ? <FormAlert tone="error">{error}</FormAlert> : null}
      <Button type="submit" variant="accent" size="lg" loading={busy} disabled={!make || !model} className="w-full sm:w-fit">
        {busy ? null : <Send aria-hidden className="rtl:-scale-x-100" />}
        {t("request.submit")}
      </Button>
    </form>
  );
}

const MAX_PHOTO = 10 * 1024 * 1024;

function PhotoStep({ requestId }: { requestId: number }) {
  const t = useTranslations("Sell.photos");
  const router = useRouter();
  const errorText = useErrorText();
  const input = useRef<HTMLInputElement>(null);
  const [uploaded, setUploaded] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const upload = async (files: FileList | null) => {
    if (!files?.length) return;
    setBusy(true);
    setError(null);
    for (const file of Array.from(files).slice(0, 12)) {
      if (file.size > MAX_PHOTO) {
        setError(t("tooBig", { name: file.name }));
        continue;
      }
      const body = new FormData();
      body.set("image", file);
      try {
        const response = await fetch(`/api/v1/acquisitions/me/requests/${requestId}/photos/`, { method: "POST", body, credentials: "same-origin" });
        if (!response.ok) {
          const payload = (await response.json().catch(() => null)) as { error?: { code?: string; message?: string } } | null;
          throw new ApiError({ status: response.status, code: payload?.error?.code ?? "error", message: payload?.error?.message ?? "" });
        }
        setUploaded((current) => [...current, URL.createObjectURL(file)]);
      } catch (failure) {
        setError(errorText(failure));
      }
    }
    setBusy(false);
    if (input.current) input.current.value = "";
  };

  return (
    <div className="grid gap-6" aria-live="polite">
      <FormAlert tone="success">{t("created")}</FormAlert>
      <div className="grid gap-2">
        <h2 className="font-display text-2xl font-semibold">{t("title")}</h2>
        <p className="text-muted-foreground">{t("subtitle")}</p>
      </div>
      {uploaded.length ? (
        <ul className="grid grid-cols-3 gap-2 sm:grid-cols-5">
          {uploaded.map((src) => (
            <li key={src} className="relative aspect-square overflow-hidden rounded-xl bg-surface-2">
              {/* eslint-disable-next-line @next/next/no-img-element -- local preview of the uploaded file */}
              <img src={src} alt="" className="size-full object-cover" />
              <CircleCheck aria-hidden className="absolute end-1.5 top-1.5 size-5 rounded-full bg-background text-success" />
            </li>
          ))}
        </ul>
      ) : null}
      {error ? <FormAlert tone="error">{error}</FormAlert> : null}
      <input ref={input} type="file" accept="image/jpeg,image/png,image/webp" multiple className="sr-only" onChange={(event) => void upload(event.target.files)} />
      <div className="flex flex-wrap gap-3">
        <Button variant="outline" size="lg" loading={busy} onClick={() => input.current?.click()} >
          {busy ? null : uploaded.length ? <ImagePlus aria-hidden /> : <Camera aria-hidden />}
          {uploaded.length ? t("more") : t("add")}
        </Button>
        <Button variant="accent" size="lg" className={cn("")} onClick={() => router.push("/account/sell")}>
          {uploaded.length ? t("done") : t("skip")}
        </Button>
      </div>
    </div>
  );
}
