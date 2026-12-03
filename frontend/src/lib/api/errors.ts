/** Mirrors the backend error envelope: {success: false, error: {code, message, details}}. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: unknown;

  constructor({ status, code, message, details }: { status: number; code: string; message: string; details?: unknown }) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details ?? null;
  }

  /** DRF validation errors arrive as {field: [messages]} in `details`. */
  fieldErrors(): Record<string, string> {
    if (!this.details || typeof this.details !== "object" || Array.isArray(this.details)) return {};
    const out: Record<string, string> = {};
    for (const [field, value] of Object.entries(this.details as Record<string, unknown>)) {
      if (Array.isArray(value) && typeof value[0] === "string") out[field] = value[0];
      else if (typeof value === "string") out[field] = value;
    }
    return out;
  }
}

export const NETWORK_ERROR_CODE = "network_error";

export function isApiError(error: unknown): error is ApiError {
  return error instanceof ApiError;
}
