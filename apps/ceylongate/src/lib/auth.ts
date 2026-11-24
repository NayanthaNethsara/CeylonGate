"use client";

import { useSyncExternalStore } from "react";

export interface StoredAuth {
  accessToken: string;
  subject: string;
  scopes: string[];
  expiresAt: number | null;
}

const VERIFIER_KEY = "ceylongate_pkce_verifier";
const STATE_KEY = "ceylongate_pkce_state";
const AUTH_KEY = "ceylongate_auth_session";
const AUTH_EVENT = "ceylongate-auth-change";
const pendingExchanges = new Map<string, Promise<StoredAuth>>();

const WSO2_SCOPES = [
  "openid",
  "profile",
  "mcp:read_wildlife",
  "mcp:read_trains",
  "mcp:book_train",
  "mcp:issue_permit",
  "mcp:update_park_status",
  "mcp:check_eta",
  "gov:read_audit",
].join(" ");

function getWso2Config() {
  const baseUrl = (process.env.NEXT_PUBLIC_WSO2_BASE_URL ?? "").replace(/\/+$/, "");
  const clientId = process.env.NEXT_PUBLIC_WSO2_CEYLONGATE_CLIENT_ID ?? "";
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

export function buildAuthFromToken(accessToken: string): StoredAuth {
  const payload = decodeJwtPayload(accessToken);
  const rawScope = typeof payload.scope === "string" ? payload.scope : "";
  return {
    accessToken,
    subject: typeof payload.sub === "string" ? payload.sub : "authenticated-user",
    scopes: rawScope ? rawScope.split(/\s+/).filter(Boolean) : [],
    expiresAt: typeof payload.exp === "number" ? payload.exp : null,
  };
}

function parseRawAuth(raw: string | null): StoredAuth | null {
  if (!raw) {
    return null;
  }
  try {
    const parsed = JSON.parse(raw) as StoredAuth;
    if (parsed.expiresAt && parsed.expiresAt * 1000 <= Date.now()) {
      return null;
    }
    return parsed;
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
  window.dispatchEvent(new Event(AUTH_EVENT));
}

export async function startOAuthLogin(): Promise<void> {
  const { baseUrl, clientId } = getWso2Config();
  if (!baseUrl || !clientId || baseUrl.includes("<your_org_name>")) {
    throw new Error(
      "Configure NEXT_PUBLIC_WSO2_BASE_URL and NEXT_PUBLIC_WSO2_CEYLONGATE_CLIENT_ID in .env",
    );
  }
  const verifier = generateRandomString(48);
  const state = generateRandomString(24);
  const challenge = await createCodeChallenge(verifier);
  window.sessionStorage.setItem(VERIFIER_KEY, verifier);
  window.sessionStorage.setItem(STATE_KEY, state);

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
      error_description?: string;
      error?: string;
    };
    if (!response.ok || !data.access_token) {
      throw new Error(data.error_description ?? data.error ?? "Token exchange failed");
    }

    window.sessionStorage.removeItem(VERIFIER_KEY);
    window.sessionStorage.removeItem(STATE_KEY);
    const auth = buildAuthFromToken(data.access_token);
    saveStoredAuth(auth);
    return auth;
  })().catch((err: unknown) => {
    pendingExchanges.delete(code);
    throw err;
  });

  pendingExchanges.set(code, exchangePromise);
  return exchangePromise;
}
