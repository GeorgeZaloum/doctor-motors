/**
 * Server-side reads for the signed-in pages. Each read is made as the person (bearer from the session
 * cookie, already refreshed by the proxy) and never cached. A failure returns null so a page can render
 * its "cannot load" state instead of crashing.
 */
import { backendGet, getSession } from "@/lib/auth/session";
import { getVehicle } from "@/lib/public-api";

export async function accountRead<T>(path: string): Promise<T | null> {
  const session = await getSession();
  if (!session) return null;
  const result = await backendGet<T>(`/api/v1/${path}`, session);
  return result.ok ? result.data : null;
}

export interface CarRef {
  id: number;
  title: string;
  year: number | null;
  cover: string | null;
  /** False when the car left the showroom (sold): the name is then a plain label, not a link. */
  listed: boolean;
}

/** Names and photos of the cars a list mentions, from the public showroom (cached there). */
export async function carRefs(ids: number[], ar: boolean): Promise<Map<number, CarRef>> {
  const unique = [...new Set(ids)].slice(0, 40);
  const rows = await Promise.all(
    unique.map(async (id): Promise<CarRef> => {
      const found = await getVehicle(id);
      if (found.state !== "ok") return { id, title: "", year: null, cover: null, listed: false };
      const v = found.vehicle;
      return {
        id,
        title: `${ar ? v.make.name_ar : v.make.name_en} ${ar ? v.model.name_ar : v.model.name_en}`,
        year: v.year,
        cover: v.cover_photo ?? v.photos[0]?.url ?? null,
        listed: true,
      };
    }),
  );
  return new Map(rows.map((row) => [row.id, row]));
}

/** The moment this request is rendered (server components render once per request). */
export const renderedAt = () => Date.now();
