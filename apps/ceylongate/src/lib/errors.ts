const AUTH_ERROR_RULES: [RegExp, string][] = [
  [
    /login\.fail\.message|invalid\.?credentials|authentication\.?fail|ABA-60002|invalid_grant/i,
    "Incorrect username, password, or verification code. Check your details and try again.",
  ],
  [
    /invalid\.?otp|sms\.otp\.verification\.failed|email\.otp|totp\.verification\.failed|invalid\.?totp|otp\.expired|code\.expired/i,
    "The verification code is incorrect or has expired. Enter a fresh code and try again.",
  ],
  [
    /account\.locked|user\.account\.locked|max\.?attempts|attempts\.exceeded/i,
    "This account is temporarily locked after too many failed attempts. Try again later or contact your administrator.",
  ],
  [
    /account\.disabled|user\.account\.disabled|user\.not\.found|account\.pending/i,
    "This account could not be found or is inactive. Check your details or contact your administrator.",
  ],
  [
    /app[- ]native|ABA-60001|direct response mode/i,
    "App-native sign-in is not enabled for this portal. Use the identity server sign-in page below.",
  ],
  [
    /flow\s*id|ABA-60004|invalid_flow/i,
    "Your sign-in session expired. Restart sign-in to continue.",
  ],
  [/access_denied/i, "Sign-in was cancelled or access was denied."],
  [/invalid_scope/i, "Requested portal permissions were not accepted by the identity server."],
  [
    /invalid_request|unauthorized_client|unsupported_response_type|invalid_client/i,
    "The sign-in request was rejected by the identity server. Please try again.",
  ],
  [
    /server_error|temporarily_unavailable/i,
    "The government identity server is temporarily unavailable. Try again shortly.",
  ],
  [
    /failed to fetch|networkerror|load failed|network request failed/i,
    "Could not reach the government identity server. Check your connection and try again.",
  ],
];

const UNRESOLVED_KEY_PATTERN = /^[a-z0-9_-]+(?:\.[a-z0-9_-]+)+$/i;
const VENDOR_CODE_PATTERN = /^[A-Z]{2,5}-\d{4,6}$/;
const DEFAULT_AUTH_ERROR = "Sign-in could not be completed. Check your details and try again.";

export function formatAuthError(raw: unknown, fallback = DEFAULT_AUTH_ERROR): string {
  const text =
    raw instanceof Error ? raw.message.trim() : typeof raw === "string" ? raw.trim() : "";
  if (!text) return fallback;

  for (const [pattern, friendly] of AUTH_ERROR_RULES) {
    if (pattern.test(text)) return friendly;
  }

  if (UNRESOLVED_KEY_PATTERN.test(text) || VENDOR_CODE_PATTERN.test(text)) {
    return fallback;
  }

  return text;
}

export function formatAuthStepMessage(message: { messageId?: string; message?: string }): string {
  const combined = `${message.messageId ?? ""} ${message.message ?? ""}`.trim();
  for (const [pattern, friendly] of AUTH_ERROR_RULES) {
    if (pattern.test(combined)) return friendly;
  }
  return formatAuthError(message.message || message.messageId);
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
