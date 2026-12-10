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
