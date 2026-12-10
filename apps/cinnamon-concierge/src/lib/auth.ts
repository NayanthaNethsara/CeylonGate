import { useSyncExternalStore } from "react";
import { startDemoSession } from "@/lib/api";

/**
 * Guest sign-in. Cinnamon keeps no guest accounts: testers use the one username and password
 * the hotel agent is configured with, and it signs a short-lived session for the demo guest. The token lives in this tab only (sessionStorage) and is dropped on
 * sign-out, on expiry, or when the agent answers 401.
 */
export interface StoredAuth {
  accessToken: string;
  subject: string;
  displayName: string;
  email: string | null;
  expiresAt: number;
}

const AUTH_KEY = "cinnamon_auth_session";
const AUTH_EVENT = "cinnamon-auth-change";

function parseRawAuth(raw: string | null): StoredAuth | null {
  if (!raw) {
    return null;
  }
  try {
    const parsed = JSON.parse(raw) as Partial<StoredAuth>;
    if (
      typeof parsed.accessToken !== "string" ||
      typeof parsed.subject !== "string" ||
      typeof parsed.expiresAt !== "number" ||
      parsed.expiresAt * 1000 <= Date.now()
    ) {
      return null;
    }
    return {
      accessToken: parsed.accessToken,
      subject: parsed.subject,
      displayName: parsed.displayName || parsed.subject,
      email: parsed.email ?? null,
      expiresAt: parsed.expiresAt,
    };
  } catch {
    return null;
  }
}

function subscribeAuth(callback: () => void): () => void {
  window.addEventListener("storage", callback);
  window.addEventListener(AUTH_EVENT, callback);
  // Re-read once the session runs out, so the app signs out on time without a request.
  const current = parseRawAuth(getRawAuthSnapshot());
  const timer = current
    ? window.setTimeout(callback, Math.max(0, current.expiresAt * 1000 - Date.now()) + 1000)
    : undefined;
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(AUTH_EVENT, callback);
    window.clearTimeout(timer);
  };
}

function getRawAuthSnapshot(): string | null {
  const raw = window.sessionStorage.getItem(AUTH_KEY);
  return parseRawAuth(raw) ? raw : null;
}

export function useStoredAuth(): StoredAuth | null {
  const raw = useSyncExternalStore(subscribeAuth, getRawAuthSnapshot, () => null);
  return parseRawAuth(raw);
}

export function clearStoredAuth(): void {
  window.sessionStorage.removeItem(AUTH_KEY);
  window.dispatchEvent(new Event(AUTH_EVENT));
}

export async function signInDemoGuest(username: string, password: string): Promise<StoredAuth> {
  const session = await startDemoSession(username, password);
  const stored: StoredAuth = {
    accessToken: session.access_token,
    subject: session.subject,
    displayName: session.name,
    email: session.subject,
    expiresAt: Math.floor(Date.now() / 1000) + session.expires_in,
  };
  window.sessionStorage.setItem(AUTH_KEY, JSON.stringify(stored));
  window.dispatchEvent(new Event(AUTH_EVENT));
  return stored;
}
