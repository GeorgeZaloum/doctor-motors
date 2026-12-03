/** Search params of the auth pages: first value only, never longer than a sane link. */
export type Search = Promise<Record<string, string | string[] | undefined>>;

export function first(value: string | string[] | undefined, max = 512): string | null {
  const raw = Array.isArray(value) ? value[0] : value;
  return raw ? raw.slice(0, max) : null;
}
