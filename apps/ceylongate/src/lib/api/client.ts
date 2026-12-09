import { extractApiError, formatHttpFallback } from "@/lib/errors";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

export const PORTAL_URL = (
  import.meta.env.NEXT_PUBLIC_GOV_PORTAL_API_URL ?? "http://localhost:8030"
).replace(/\/+$/, "");
export const GATEWAY_URL = (
  import.meta.env.NEXT_PUBLIC_GOV_MCP_GATEWAY_URL ?? "http://localhost:8000"
).replace(/\/+$/, "");

export type Options = {
  method?: string;
  body?: unknown;
  token?: string | null;
  idToken?: string | null;
};

async function request<T>(base: string, path: string, options: Options = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  if (options.token) headers.Authorization = `Bearer ${options.token}`;
  if (options.idToken) headers["X-CG-Id-Token"] = options.idToken;
  let response: Response;
  try {
    response = await fetch(`${base}${path}`, {
      method: options.method ?? (options.body !== undefined ? "POST" : "GET"),
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    });
  } catch {
    throw new ApiError(0, "UNREACHABLE", formatHttpFallback(0));
  }
  const text = await response.text();
  let payload: unknown = null;
  try {
    payload = text ? JSON.parse(text) : null;
  } catch {
    payload = null;
  }
  if (!response.ok) {
    const resolved = extractApiError(payload, text, response.status);
    throw new ApiError(response.status, resolved.code, resolved.message);
  }
  return payload as T;
}

export const portal = <T>(path: string, options?: Options) => request<T>(PORTAL_URL, path, options);
export const gatewayApi = <T>(path: string, options?: Options) =>
  request<T>(GATEWAY_URL, path, options);
