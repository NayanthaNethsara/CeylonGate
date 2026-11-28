import { useSyncExternalStore } from "react";

export interface StoredAuth {
  accessToken: string;
  subject: string;
  displayName: string;
  email: string | null;
  scopes: string[];
  expiresAt: number | null;
}

const VERIFIER_KEY = "cinnamon_pkce_verifier";
const STATE_KEY = "cinnamon_pkce_state";
const AUTH_KEY = "cinnamon_auth_session";
const RETURN_TO_KEY = "cinnamon_auth_return_to";
const AUTH_EVENT = "cinnamon-auth-change";
const pendingExchanges = new Map<string, Promise<StoredAuth>>();

export const REQUESTED_PUBLIC_SCOPES = [
  "railways:read",
  "railways:book",
  "wildlife:read",
  "wildlife:book",
  "immigration:eta.submit",
] as const;

const WSO2_SCOPES = ["openid", "profile", "email", ...REQUESTED_PUBLIC_SCOPES].join(" ");

function getWso2Config() {
  const baseUrl = (import.meta.env.NEXT_PUBLIC_WSO2_BASE_URL ?? "").replace(/\/+$/, "");
  const clientId = import.meta.env.NEXT_PUBLIC_WSO2_CINNAMON_CLIENT_ID ?? "";
  return { baseUrl, clientId };
}

export function isWso2Configured(): boolean {
  const { baseUrl, clientId } = getWso2Config();
  return Boolean(baseUrl && clientId && !baseUrl.includes("<your_org_name>"));
}

function base64UrlEncode(bytes: Uint8Array): string {
  let binary = "";
  for (const byte of bytes) {
    binary += String.fromCharCode(byte);
  }
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function generateRandomString(byteLength: number): string {
  const bytes = new Uint8Array(byteLength);
  crypto.getRandomValues(bytes);
  return base64UrlEncode(bytes);
}

async function createCodeChallenge(verifier: string): Promise<string> {
  const encoded = new TextEncoder().encode(verifier);
  const digest = await crypto.subtle.digest("SHA-256", encoded);
  return base64UrlEncode(new Uint8Array(digest));
}

export function decodeJwtPayload(token: string): Record<string, unknown> {
  try {
    const parts = token.split(".");
    if (parts.length < 2) {
      return {};
    }
    const normalized = parts[1].replace(/-/g, "+").replace(/_/g, "/");
    const padded = normalized.padEnd(normalized.length + ((4 - (normalized.length % 4)) % 4), "=");
    return JSON.parse(atob(padded)) as Record<string, unknown>;
  } catch {
    return {};
  }
}

function readNonEmptyString(value: unknown): string | null {
  return typeof value === "string" && value.trim() ? value.trim() : null;
}

function resolveDisplayName(
  idPayload: Record<string, unknown>,
  accessPayload: Record<string, unknown>,
  subject: string,
): string {
  const fullName = readNonEmptyString(idPayload.name);
  if (fullName) {
    return fullName;
  }
  const givenName = readNonEmptyString(idPayload.given_name);
  const familyName = readNonEmptyString(idPayload.family_name);
  if (givenName && familyName) {
    return `${givenName} ${familyName}`;
  }
  if (givenName) {
    return givenName;
  }
  return (
    readNonEmptyString(idPayload.preferred_username) ??
    readNonEmptyString(idPayload.username) ??
    readNonEmptyString(idPayload.email) ??
    readNonEmptyString(accessPayload.username) ??
    readNonEmptyString(accessPayload.email) ??
    subject
  );
}

export function sanitizeReturnTo(raw: string | null | undefined, fallback: string): string {
  if (!raw) {
    return fallback;
  }
  const trimmed = raw.trim();
  return trimmed.startsWith("/") && !trimmed.startsWith("//") ? trimmed : fallback;
}

export function consumeReturnTo(fallback: string): string {
  const raw = window.sessionStorage.getItem(RETURN_TO_KEY);
  window.sessionStorage.removeItem(RETURN_TO_KEY);
  return sanitizeReturnTo(raw, fallback);
}

export function buildAuthFromToken(accessToken: string, idToken?: string): StoredAuth {
  const payload = decodeJwtPayload(accessToken);
  const idPayload = idToken ? decodeJwtPayload(idToken) : {};
  const rawScope = typeof payload.scope === "string" ? payload.scope : "";
  const subject = readNonEmptyString(payload.sub) ?? "guest-user";
  const email = readNonEmptyString(idPayload.email) ?? readNonEmptyString(payload.email);
  return {
    accessToken,
    subject,
    displayName: resolveDisplayName(idPayload, payload, subject),
    email,
    scopes: rawScope ? rawScope.split(/\s+/).filter(Boolean) : [],
    expiresAt: typeof payload.exp === "number" ? payload.exp : null,
  };
}

function parseRawAuth(raw: string | null): StoredAuth | null {
  if (!raw) {
    return null;
  }
  try {
    const parsed = JSON.parse(raw) as Partial<StoredAuth> & {
      accessToken: string;
      subject: string;
    };
    if (parsed.expiresAt && parsed.expiresAt * 1000 <= Date.now()) {
      return null;
    }
    return {
      accessToken: parsed.accessToken,
      subject: parsed.subject,
      displayName: parsed.displayName || parsed.subject,
      email: parsed.email ?? null,
      scopes: Array.isArray(parsed.scopes) ? parsed.scopes : [],
      expiresAt: typeof parsed.expiresAt === "number" ? parsed.expiresAt : null,
    };
  } catch {
    return null;
  }
}

function subscribeAuth(callback: () => void): () => void {
  window.addEventListener("storage", callback);
  window.addEventListener(AUTH_EVENT, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(AUTH_EVENT, callback);
  };
}

function getRawAuthSnapshot(): string | null {
  return window.sessionStorage.getItem(AUTH_KEY);
}

export function useStoredAuth(): StoredAuth | null {
  const raw = useSyncExternalStore(subscribeAuth, getRawAuthSnapshot, () => null);
  return parseRawAuth(raw);
}

export function saveStoredAuth(auth: StoredAuth): void {
  window.sessionStorage.setItem(AUTH_KEY, JSON.stringify(auth));
  window.dispatchEvent(new Event(AUTH_EVENT));
}

export function clearStoredAuth(): void {
  window.sessionStorage.removeItem(AUTH_KEY);
  window.sessionStorage.removeItem(VERIFIER_KEY);
  window.sessionStorage.removeItem(STATE_KEY);
  window.sessionStorage.removeItem(RETURN_TO_KEY);
  window.dispatchEvent(new Event(AUTH_EVENT));
}

export async function startOAuthLogin(returnTo?: string): Promise<void> {
  const { baseUrl, clientId } = getWso2Config();
  if (!baseUrl || !clientId || baseUrl.includes("<your_org_name>")) {
    throw new Error(
      "Authentication provider is not configured. Check WSO2 settings in your environment.",
    );
  }
  const verifier = generateRandomString(48);
  const state = generateRandomString(24);
  const challenge = await createCodeChallenge(verifier);
  window.sessionStorage.setItem(VERIFIER_KEY, verifier);
  window.sessionStorage.setItem(STATE_KEY, state);
  if (returnTo) {
    window.sessionStorage.setItem(RETURN_TO_KEY, sanitizeReturnTo(returnTo, "/"));
  } else {
    window.sessionStorage.removeItem(RETURN_TO_KEY);
  }

  const params = new URLSearchParams({
    response_type: "code",
    client_id: clientId,
    redirect_uri: `${window.location.origin}/api/auth/callback`,
    scope: WSO2_SCOPES,
    state,
    code_challenge: challenge,
    code_challenge_method: "S256",
  });
  window.open(`${baseUrl}/oauth2/authorize?${params.toString()}`, "_self");
}

export function exchangeCodeForToken(code: string, returnedState: string): Promise<StoredAuth> {
  const existing = pendingExchanges.get(code);
  if (existing) {
    return existing;
  }

  const exchangePromise = (async () => {
    const { baseUrl, clientId } = getWso2Config();
    const expectedState = window.sessionStorage.getItem(STATE_KEY);
    const verifier = window.sessionStorage.getItem(VERIFIER_KEY);

    if (!expectedState || expectedState !== returnedState || !verifier) {
      throw new Error("OAuth state or PKCE verifier mismatch");
    }

    const body = new URLSearchParams({
      grant_type: "authorization_code",
      client_id: clientId,
      code,
      redirect_uri: `${window.location.origin}/api/auth/callback`,
      code_verifier: verifier,
    });

    const response = await fetch(`${baseUrl}/oauth2/token`, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: body.toString(),
    });
    const data = (await response.json()) as {
      access_token?: string;
      id_token?: string;
      error_description?: string;
      error?: string;
    };
    if (!response.ok || !data.access_token) {
      throw new Error(data.error_description ?? data.error ?? "Token exchange failed");
    }

    window.sessionStorage.removeItem(VERIFIER_KEY);
    window.sessionStorage.removeItem(STATE_KEY);
    const auth = buildAuthFromToken(data.access_token, data.id_token);
    saveStoredAuth(auth);
    return auth;
  })().catch((err: unknown) => {
    pendingExchanges.delete(code);
    throw err;
  });

  pendingExchanges.set(code, exchangePromise);
  return exchangePromise;
}

export async function signInDemoGuest(): Promise<StoredAuth> {
  const hotelUrl = (
    import.meta.env.NEXT_PUBLIC_HOTEL_AGENT_URL ??
    import.meta.env.NEXT_PUBLIC_AGENT_B2B_URL ??
    "http://localhost:8100"
  ).replace(/\/+$/, "");
  const response = await fetch(`${hotelUrl}/api/concierge/demo-login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email: "anna@example.de", name: "Anna Müller" }),
  });
  if (!response.ok) {
    throw new Error(`Demo sign-in failed (${response.status})`);
  }
  const data = (await response.json()) as { access_token: string; name: string };
  const auth = buildAuthFromToken(data.access_token);
  const stored = { ...auth, displayName: data.name };
  saveStoredAuth(stored);
  return stored;
}
