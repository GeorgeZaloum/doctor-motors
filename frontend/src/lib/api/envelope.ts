import { ApiError } from "./errors";

/** `pagination` block added by backend/shared/pagination.py (EnvelopePagination). */
export interface Pagination {
  count: number;
  page: number;
  pages: number;
  next: string | null;
  previous: string | null;
}

export interface Page<T> {
  items: T[];
  pagination: Pagination;
}

/**
 * drf-spectacular documents single objects without the envelope and paginated lists with it,
 * so the schema type of a list endpoint is `{success, data: T[], pagination}`.
 */
export type Unwrapped<T> = T extends { data?: infer D; pagination?: unknown }
  ? D extends (infer Item)[]
    ? Page<Item>
    : D
  : T;

interface FetchResult {
  data?: unknown;
  error?: unknown;
  response: Response;
}

type Body = { success?: boolean; data?: unknown; pagination?: Pagination; error?: { code?: string; message?: string; details?: unknown } };

/** The one place that turns `{success, data | error, pagination}` into data or a thrown ApiError. */
export function unwrap<R extends FetchResult>(result: R): Unwrapped<NonNullable<R["data"]>> {
  const { response } = result;
  if (response.status === 204) return undefined as Unwrapped<NonNullable<R["data"]>>;

  const body = (response.ok ? result.data : result.error) as Body | undefined;

  if (!response.ok || body?.success === false) {
    throw new ApiError({
      status: response.status,
      code: body?.error?.code ?? `http_${response.status}`,
      message: body?.error?.message ?? response.statusText,
      details: body?.error?.details,
    });
  }

  if (body && "pagination" in body && body.pagination) {
    return { items: body.data as unknown[], pagination: body.pagination } as Unwrapped<NonNullable<R["data"]>>;
  }
  return (body && "success" in body ? body.data : body) as Unwrapped<NonNullable<R["data"]>>;
}

type ListItem<T> = T extends (infer Item)[] ? Item : T extends { data?: (infer Item)[] } ? Item : never;

/**
 * For list endpoints that the backend paginates by hand (`shared.pagination.paginated_response`):
 * the schema only knows the item array, while the body carries `pagination` too.
 */
export function unwrapPage<R extends FetchResult>(result: R): Page<ListItem<NonNullable<R["data"]>>> {
  const value = unwrap(result) as unknown;
  if (Array.isArray(value)) {
    return { items: value, pagination: { count: value.length, page: 1, pages: 1, next: null, previous: null } };
  }
  return value as Page<ListItem<NonNullable<R["data"]>>>;
}
