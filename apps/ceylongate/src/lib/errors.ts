export type AuthErrorKey =
  | "errors.auth.invalid_credentials"
  | "errors.auth.invalid_otp"
  | "errors.auth.account_locked"
  | "errors.auth.account_disabled"
  | "errors.auth.app_native_disabled"
  | "errors.auth.session_expired"
  | "errors.auth.access_denied"
  | "errors.auth.invalid_scope"
  | "errors.auth.invalid_request"
  | "errors.auth.server_error"
  | "errors.auth.network_error"
  | "errors.auth.default";

export type HttpErrorKey =
  | "errors.http.offline"
  | "errors.http.401"
  | "errors.http.403"
  | "errors.http.404"
  | "errors.http.422"
  | "errors.http.429"
  | "errors.http.500"
  | "errors.http.generic";

const AUTH_ERROR_RULES: [RegExp, AuthErrorKey][] = [
  [
    /login\.fail\.message|invalid\.?credentials|authentication\.?fail|ABA-60002|invalid_grant/i,
    "errors.auth.invalid_credentials",
  ],
  [
    /invalid\.?otp|sms\.otp\.verification\.failed|email\.otp|totp\.verification\.failed|invalid\.?totp|otp\.expired|code\.expired/i,
    "errors.auth.invalid_otp",
  ],
  [
    /account\.locked|user\.account\.locked|max\.?attempts|attempts\.exceeded/i,
    "errors.auth.account_locked",
  ],
  [
    /account\.disabled|user\.account\.disabled|user\.not\.found|account\.pending/i,
    "errors.auth.account_disabled",
  ],
  [/app[- ]native|ABA-60001|direct response mode/i, "errors.auth.app_native_disabled"],
  [/flow\s*id|ABA-60004|invalid_flow/i, "errors.auth.session_expired"],
  [/access_denied/i, "errors.auth.access_denied"],
  [/invalid_scope/i, "errors.auth.invalid_scope"],
  [
    /invalid_request|unauthorized_client|unsupported_response_type|invalid_client/i,
    "errors.auth.invalid_request",
  ],
  [/server_error|temporarily_unavailable/i, "errors.auth.server_error"],
  [/failed to fetch|networkerror|load failed|network request failed/i, "errors.auth.network_error"],
];

const AUTH_ENGLISH: Record<AuthErrorKey, string> = {
  "errors.auth.invalid_credentials":
    "Incorrect username, password, or verification code. Check your details and try again.",
  "errors.auth.invalid_otp":
    "The verification code is incorrect or has expired. Enter a fresh code and try again.",
  "errors.auth.account_locked":
    "This account is temporarily locked after too many failed attempts. Try again later or contact your administrator.",
  "errors.auth.account_disabled":
    "This account could not be found or is inactive. Check your details or contact your administrator.",
  "errors.auth.app_native_disabled":
    "App-native sign-in is not enabled for this portal. Use the identity server sign-in page below.",
  "errors.auth.session_expired": "Your sign-in session expired. Restart sign-in to continue.",
  "errors.auth.access_denied": "Sign-in was cancelled or access was denied.",
  "errors.auth.invalid_scope":
    "Requested portal permissions were not accepted by the identity server.",
  "errors.auth.invalid_request":
    "The sign-in request was rejected by the identity server. Please try again.",
  "errors.auth.server_error":
    "The government identity server is temporarily unavailable. Try again shortly.",
  "errors.auth.network_error":
    "Could not reach the government identity server. Check your connection and try again.",
  "errors.auth.default": "Sign-in could not be completed. Check your details and try again.",
};

const UNRESOLVED_KEY_PATTERN = /^[a-z0-9_-]+(?:\.[a-z0-9_-]+)+$/i;
const VENDOR_CODE_PATTERN = /^[A-Z]{2,5}-\d{4,6}$/;

function rawErrorText(raw: unknown): string {
  return raw instanceof Error ? raw.message.trim() : typeof raw === "string" ? raw.trim() : "";
}

export function resolveAuthErrorKey(raw: unknown): AuthErrorKey | null {
  const text = rawErrorText(raw);
  if (!text) return "errors.auth.default";
  for (const [pattern, key] of AUTH_ERROR_RULES) {
    if (pattern.test(text)) return key;
  }
  if (UNRESOLVED_KEY_PATTERN.test(text) || VENDOR_CODE_PATTERN.test(text)) {
    return "errors.auth.default";
  }
  return null;
}

export function resolveAuthStepErrorKey(message: {
  messageId?: string;
  message?: string;
}): AuthErrorKey | null {
  const combined = `${message.messageId ?? ""} ${message.message ?? ""}`.trim();
  for (const [pattern, key] of AUTH_ERROR_RULES) {
    if (pattern.test(combined)) return key;
  }
  return resolveAuthErrorKey(message.message || message.messageId);
}

export function formatAuthError(
  raw: unknown,
  fallback = AUTH_ENGLISH["errors.auth.default"],
): string {
  const text = rawErrorText(raw);
  if (!text) return fallback;
  const key = resolveAuthErrorKey(raw);
  if (key === "errors.auth.default") return fallback;
  return key ? AUTH_ENGLISH[key] : text;
}

export function formatAuthStepMessage(message: { messageId?: string; message?: string }): string {
  const key = resolveAuthStepErrorKey(message);
  if (key) return AUTH_ENGLISH[key];
  return formatAuthError(message.message || message.messageId);
}

export function resolveHttpErrorKey(status: number): HttpErrorKey {
  if (status === 0) return "errors.http.offline";
  if (status === 401) return "errors.http.401";
  if (status === 403) return "errors.http.403";
  if (status === 404) return "errors.http.404";
  if (status === 422) return "errors.http.422";
  if (status === 429) return "errors.http.429";
  if (status >= 500) return "errors.http.500";
  return "errors.http.generic";
}

export function formatHttpFallback(status: number, serviceLabel = "CeylonGate"): string {
  if (status === 0) {
    return `Unable to reach ${serviceLabel} services right now. Check your connection and try again.`;
  }
  if (status === 401) return "Your session has expired. Please sign in again.";
  if (status === 403) return "You do not have permission to perform this action.";
  if (status === 404) return "The requested record could not be found.";
  if (status === 422) return "Some submitted details are invalid. Check your input and try again.";
  if (status === 429) return "Too many requests. Please wait a moment and try again.";
  if (status >= 500) {
    return "A server error occurred while processing your request. Please try again shortly.";
  }
  return `Request failed (${status}). Please try again.`;
}

function formatValidationDetail(detail: unknown): string | null {
  if (typeof detail === "string" && detail.trim()) return detail.trim();
  if (!Array.isArray(detail)) return null;

  const items = detail
    .map((entry) => {
      if (!entry || typeof entry !== "object") return null;
      const item = entry as { loc?: unknown[]; msg?: unknown };
      const msg = typeof item.msg === "string" ? item.msg.trim() : "";
      if (!msg) return null;
      const field = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : null;
      return typeof field === "string" && field !== "body" ? `${field}: ${msg}` : msg;
    })
    .filter((line): line is string => Boolean(line));

  return items.length > 0 ? items.join("; ") : null;
}

export function extractApiError(
  payload: unknown,
  rawText: string,
  status: number,
  serviceLabel = "CeylonGate",
): { code: string; message: string } {
  if (payload && typeof payload === "object") {
    const record = payload as {
      error?: { code?: unknown; message?: unknown };
      detail?: unknown;
      message?: unknown;
    };
    const code = typeof record.error?.code === "string" ? record.error.code : "HTTP_ERROR";
    if (typeof record.error?.message === "string" && record.error.message.trim()) {
      return { code, message: record.error.message.trim() };
    }
    const detailMessage = formatValidationDetail(record.detail);
    if (detailMessage) {
      return { code, message: detailMessage };
    }
    if (typeof record.message === "string" && record.message.trim()) {
      return { code, message: record.message.trim() };
    }
  }

  const trimmed = rawText.trim();
  if (trimmed && !trimmed.startsWith("<") && trimmed.length <= 240) {
    return { code: "HTTP_ERROR", message: trimmed };
  }

  return { code: "HTTP_ERROR", message: formatHttpFallback(status, serviceLabel) };
}
