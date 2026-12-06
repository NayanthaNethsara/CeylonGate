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
    "This account is temporarily locked after too many failed attempts. Try again later.",
  ],
  [
    /account\.disabled|user\.account\.disabled|user\.not\.found|account\.pending/i,
    "This account could not be found or is inactive.",
  ],
  [/access_denied/i, "Sign-in was cancelled or access was denied."],
  [/invalid_scope/i, "Requested permissions were not accepted by the identity server."],
  [
    /invalid_request|unauthorized_client|unsupported_response_type|invalid_client/i,
    "The sign-in request was rejected by the identity server. Please try again.",
  ],
  [
    /server_error|temporarily_unavailable/i,
    "The identity server is temporarily unavailable. Try again shortly.",
  ],
  [
    /failed to fetch|networkerror|load failed|network request failed/i,
    "Could not reach the identity server. Check your connection and try again.",
  ],
];

const UNRESOLVED_KEY_PATTERN = /^[a-z0-9_-]+(?:\.[a-z0-9_-]+)+$/i;
const VENDOR_CODE_PATTERN = /^[A-Z]{2,5}-\d{4,6}$/;

export function formatAuthError(
  raw: unknown,
  fallback = "Sign-in could not be completed. Please try again.",
): string {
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

export function formatHttpFallback(status: number): string {
  if (status === 0) {
    return "Unable to reach the concierge service right now. Check your connection and try again.";
  }
  if (status === 401) return "Your session has expired. Please sign in again.";
  if (status === 403) return "You do not have permission to perform this action.";
  if (status === 404) return "The requested trip or resource could not be found.";
  if (status === 422) return "Some details were invalid. Check your message and try again.";
  if (status === 429) return "Too many requests. Please wait a moment and try again.";
  if (status >= 500) {
    return "A server error occurred while planning your trip. Please try again shortly.";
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

export function resolveApiErrorMessage(payload: unknown, text: string, status: number): string {
  if (payload && typeof payload === "object") {
    const record = payload as {
      error?: { message?: unknown };
      detail?: unknown;
      message?: unknown;
    };
    if (typeof record.error?.message === "string" && record.error.message.trim()) {
      return record.error.message.trim();
    }
    const detailMessage = formatValidationDetail(record.detail);
    if (detailMessage) {
      return detailMessage;
    }
    if (typeof record.message === "string" && record.message.trim()) {
      return record.message.trim();
    }
  }
  const trimmed = text.trim();
  if (trimmed && !trimmed.startsWith("<") && trimmed.length <= 240) {
    return trimmed;
  }
  return formatHttpFallback(status);
}
