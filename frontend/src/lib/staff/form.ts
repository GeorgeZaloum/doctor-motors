/**
 * Plain-data descriptions of staff forms and filters. Server pages build them (labels already translated, options
 * already loaded) and hand them to the client form/filter components, which only render and send them.
 */

export interface Choice {
  value: string;
  label: string;
}

export type FieldKind =
  | "text"
  | "email"
  | "tel"
  | "number"
  | "money"
  | "textarea"
  | "select"
  | "multi"
  | "checkbox"
  | "date"
  | "datetime"
  | "time"
  | "file";

export interface FieldSpec {
  name: string;
  label: string;
  kind: FieldKind;
  required?: boolean;
  options?: Choice[];
  /** Initial value (string for inputs, boolean for checkboxes, string[] for multi). */
  value?: string | boolean | string[] | null;
  help?: string;
  placeholder?: string;
  min?: number;
  max?: number;
  /** Spans the full row in the two-column grid. */
  wide?: boolean;
  /** For a select whose options depend on another select (e.g. models of a make): option.group must match it. */
  dependsOn?: string;
  /** Sent under another name or nested: "trade_in_car.vin". */
  sendAs?: string;
  /** Sent as a JSON number, not a string. */
  integer?: boolean;
}

/** Options with a group (dependent selects). */
export interface GroupedChoice extends Choice {
  group?: string;
}

export type Method = "POST" | "PUT" | "PATCH" | "DELETE";

export interface FilterSpec {
  name: string;
  label: string;
  kind: "search" | "select" | "date";
  options?: Choice[];
}

/** Turns a FormData from a spec'd form into the JSON body the backend expects. Empty optional fields are left out. */
export function bodyFrom(fields: FieldSpec[], data: FormData, fixed: Record<string, unknown> = {}): Record<string, unknown> {
  const body: Record<string, unknown> = { ...fixed };
  const put = (path: string, value: unknown) => {
    const keys = path.split(".");
    let node = body;
    for (const key of keys.slice(0, -1)) {
      node[key] = (node[key] as Record<string, unknown>) ?? {};
      node = node[key] as Record<string, unknown>;
    }
    node[keys[keys.length - 1]] = value;
  };
  for (const field of fields) {
    const target = field.sendAs ?? field.name;
    if (field.kind === "checkbox") {
      put(target, data.get(field.name) === "on");
      continue;
    }
    if (field.kind === "multi") {
      put(target, data.getAll(field.name).map(String));
      continue;
    }
    if (field.kind === "file") continue;
    const raw = String(data.get(field.name) ?? "").trim();
    if (!raw) {
      if (field.required) put(target, "");
      continue;
    }
    if (field.integer || field.kind === "number") put(target, Number(raw));
    else put(target, raw);
  }
  return body;
}
