import type { ApiError } from "../types/api";

/**
 * Transport layer for the FastAPI backend.
 *
 * The base URL comes from `VITE_API_BASE_URL` and never appears in components:
 * every request goes through this module.
 */
const env = import.meta.env as Record<string, string | undefined>;

export const API_BASE_URL = (env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000").replace(
  /\/+$/,
  "",
);

const parsedTimeout = Number(env.VITE_API_TIMEOUT_MS ?? 60000);
export const API_TIMEOUT_MS =
  Number.isFinite(parsedTimeout) && parsedTimeout >= 1000 ? parsedTimeout : 60000;

export class ApiRequestError extends Error {
  readonly code: string;
  readonly status: number;

  constructor({ code, message }: ApiError, status = 400) {
    super(message);
    this.name = "ApiRequestError";
    this.code = code;
    this.status = status;
  }
}

async function readError(response: Response): Promise<ApiError> {
  const fallback: ApiError = {
    code: "REQUEST_FAILED",
    message: `Request failed with status ${response.status}.`,
  };
  try {
    const parsed = (await response.json()) as { error?: ApiError };
    return parsed.error ?? fallback;
  } catch {
    return fallback;
  }
}

export async function http<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  const controller = init?.signal ? null : new AbortController();
  const timeout = controller
    ? window.setTimeout(() => controller.abort(), API_TIMEOUT_MS)
    : null;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      signal: init?.signal ?? controller?.signal,
      headers: {
        Accept: "application/json",
        ...(init?.body ? { "Content-Type": "application/json" } : {}),
        ...(init?.headers ?? {}),
      },
    });
  } catch (error) {
    const timedOut = error instanceof DOMException && error.name === "AbortError";
    throw new ApiRequestError(
      {
        code: timedOut ? "REQUEST_TIMEOUT" : "NETWORK_ERROR",
        message: timedOut
          ? `The MemoryMesh API did not respond within ${Math.round(API_TIMEOUT_MS / 1000)} seconds. Please try again.`
          : `Cannot reach the MemoryMesh API at ${API_BASE_URL}. Start the backend and try again.`,
      },
      0,
    );
  } finally {
    if (timeout !== null) window.clearTimeout(timeout);
  }

  if (!response.ok) {
    throw new ApiRequestError(await readError(response), response.status);
  }

  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export function toErrorMessage(error: unknown): string {
  if (error instanceof Error) return error.message;
  return "Something went wrong. Please try again.";
}
