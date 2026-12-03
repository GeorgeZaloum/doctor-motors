/**
 * Vehicle vocabulary for staff pages (body types, fuels, gearboxes, ...) and the make → model choices, read from
 * the public catalog endpoints (cached there).
 */
import { getMakes, getModels, getOptions } from "@/lib/public-api";

import type { Choice, GroupedChoice } from "./form";

export type VocabGroup =
  | "body_types"
  | "fuel_types"
  | "transmissions"
  | "drivetrains"
  | "conditions"
  | "regional_specs"
  | "interior_materials"
  | "accident_history"
  | "paint_condition"
  | "feature_categories"
  | "sources"
  | "usages"
  | "statuses";

interface RawOption {
  value: string;
  ar: string;
  en: string;
}

export async function vocab(ar: boolean) {
  const options = (await getOptions()) as unknown as (Record<string, RawOption[] | unknown> & { features?: unknown }) | null;
  const list = (group: VocabGroup): RawOption[] => (Array.isArray(options?.[group]) ? (options?.[group] as RawOption[]) : []);
  return {
    choices: (group: VocabGroup): Choice[] => list(group).map((o) => ({ value: o.value, label: ar ? o.ar : o.en })),
    label: (group: VocabGroup, value: string | null | undefined): string => {
      if (!value) return "—";
      const found = list(group).find((o) => o.value === value);
      return found ? (ar ? found.ar : found.en) : value;
    },
    raw: options,
  };
}

export type Vocab = Awaited<ReturnType<typeof vocab>>;

/** Makes, and every make's models grouped by the make id (for a dependent model select). */
export async function makeModelChoices(ar: boolean): Promise<{ makes: Choice[]; models: GroupedChoice[]; makeName: Map<number, string>; modelName: Map<number, string> }> {
  const makes = ((await getMakes()) ?? []) as { id: number; name_ar: string; name_en: string }[];
  const modelLists = await Promise.all(makes.map((make) => getModels(make.id)));
  const models: GroupedChoice[] = [];
  const modelName = new Map<number, string>();
  makes.forEach((make, index) => {
    for (const model of (modelLists[index] ?? []) as { id: number; name_ar: string; name_en: string }[]) {
      const label = ar ? model.name_ar : model.name_en;
      models.push({ value: String(model.id), label, group: String(make.id) });
      modelName.set(model.id, label);
    }
  });
  return {
    makes: makes.map((make) => ({ value: String(make.id), label: ar ? make.name_ar : make.name_en })),
    models,
    makeName: new Map(makes.map((make) => [make.id, ar ? make.name_ar : make.name_en])),
    modelName,
  };
}
