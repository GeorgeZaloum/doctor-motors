import type { CatalogOptions, Option } from "@/lib/public-api";

/** Vocabulary lookup tables: `labels[group][value]` → the option with its Arabic and English label. */
export type Labels = Record<string, Record<string, Option>>;

export function labelTables(options: CatalogOptions | null): Labels {
  const table = (list: Option[] | undefined) => Object.fromEntries((list ?? []).map((o) => [o.value, o]));
  return {
    body_types: table(options?.body_types),
    fuel_types: table(options?.fuel_types),
    transmissions: table(options?.transmissions),
    conditions: table(options?.conditions),
    drivetrains: table(options?.drivetrains),
    regional_specs: table(options?.regional_specs),
    interior_materials: table(options?.interior_materials),
    accident_history: table(options?.accident_history),
    paint_condition: table(options?.paint_condition),
    feature_categories: table(options?.feature_categories),
  };
}
