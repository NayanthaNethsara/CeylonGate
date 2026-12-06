import { useSyncExternalStore } from "react";
import { portal } from "@/lib/api";
import { formatAuthError, formatAuthStepMessage, formatHttpFallback } from "@/lib/errors";

export type LoginAudience = "citizen" | "staff" | "partner";

export interface StoredAuth {
  accessToken: string;
  idToken: string | null;
  subject: string;
  displayName: string;
  email: string | null;
  scopes: string[];
  expiresAt: number | null;
}

export type AuthParam = {
  param: string;
  type: string;
  order: number;
  displayName?: string;
  i18nKey?: string;
  confidential?: boolean;
  isConfidential?: boolean;
};

export type Authenticator = {
  authenticatorId: string;
  authenticator?: string;
  idp?: string;
  metadata?: {
    i18nKey?: string;
    promptType?: "USER_PROMPT" | "INTERNAL_PROMPT" | "REDIRECTION_PROMPT";
    params?: AuthParam[];
    additionalData?: Record<string, string>;
  };
  requiredParams?: string[];
};

export type AuthMessage = {
  type: string;
  messageId?: string;
  message: string;
};

export type AuthStep = {
  flowId: string;
  stepType: "AUTHENTICATOR_PROMPT" | "MULTI_OPTIONS_PROMPT";
  authenticators: Authenticator[];
  messages: AuthMessage[];
  authnUrl: string;
};

type FlowResponse = {
  flowId?: string;
  flowStatus?: "INCOMPLETE" | "FAIL_INCOMPLETE" | "FAILED_INCOMPLETE" | "SUCCESS_COMPLETED";
  nextStep?: {
    stepType: AuthStep["stepType"];
    authenticators?: Authenticator[];
    messages?: AuthMessage[];
  };
  links?: { name: string; href: string; method: string }[];
  authData?: { code?: string };
  code?: string;
  description?: string;
  message?: string;
};

export type FlowResult = { status: "next"; step: AuthStep } | { status: "done"; auth: StoredAuth };

const VERIFIER_KEY = "ceylongate_pkce_verifier";
const STATE_KEY = "ceylongate_pkce_state";
const CLIENT_ID_KEY = "ceylongate_pkce_client_id";
const AUTH_KEY = "ceylongate_auth_session";
const RETURN_TO_KEY = "ceylongate_auth_return_to";
const AUTH_EVENT = "ceylongate-auth-change";
const CALLBACK_PATH = "/api/auth/callback";
const pendingExchanges = new Map<string, Promise<StoredAuth>>();

const WSO2_SCOPES = [
  "openid",
  "profile",
  "email",
  "railways:read",
  "railways:book",
  "wildlife:read",
  "wildlife:book",
  "immigration:eta.submit",
  "wildlife:group.request",
].join(" ");

export function clientIdForAudience(audience: LoginAudience = "citizen"): string {
  const staffClientId = import.meta.env.NEXT_PUBLIC_WSO2_STAFF_CLIENT_ID ?? "";
  if (audience === "staff" && staffClientId) {
    return staffClientId;
  }
  return import.meta.env.NEXT_PUBLIC_WSO2_CEYLONGATE_CLIENT_ID ?? "";
}

function getWso2Config(audience: LoginAudience = "citizen") {
  const baseUrl = (import.meta.env.NEXT_PUBLIC_WSO2_BASE_URL ?? "").replace(/\/+$/, "");
  return { baseUrl, clientId: clientIdForAudience(audience) };
}

export function isWso2Configured(): boolean {
  const { baseUrl, clientId } = getWso2Config();
  return Boolean(baseUrl && clientId && !baseUrl.includes("<your_org_name>"));
}

function requireWso2Config(audience: LoginAudience = "citizen") {
  const config = getWso2Config(audience);
  if (!config.baseUrl || !config.clientId || config.baseUrl.includes("<your_org_name>")) {
    throw new Error("The identity server is not configured. Check the WSO2 settings in .env.");
  }
  return config;
}

function redirectUri(): string {
  return `${window.location.origin}${CALLBACK_PATH}`;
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

function decodeJwtPayload(token: string): Record<string, unknown> {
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

export function rememberReturnTo(returnTo: string): void {
  window.sessionStorage.setItem(RETURN_TO_KEY, sanitizeReturnTo(returnTo, "/"));
}

export function consumeReturnTo(fallback: string): string {
  const raw = window.sessionStorage.getItem(RETURN_TO_KEY);
  window.sessionStorage.removeItem(RETURN_TO_KEY);
  return sanitizeReturnTo(raw, fallback);
}

function buildAuthFromToken(accessToken: string, idToken?: string): StoredAuth {
  const payload = decodeJwtPayload(accessToken);
  const idPayload = idToken ? decodeJwtPayload(idToken) : {};
  const rawScope = typeof payload.scope === "string" ? payload.scope : "";
  const subject = readNonEmptyString(payload.sub) ?? "authenticated-user";
  const email = readNonEmptyString(idPayload.email) ?? readNonEmptyString(payload.email);
  return {
    accessToken,
    idToken: idToken ?? null,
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
      idToken: typeof parsed.idToken === "string" ? parsed.idToken : null,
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

function saveStoredAuth(auth: StoredAuth): void {
  window.sessionStorage.setItem(AUTH_KEY, JSON.stringify(auth));
  window.dispatchEvent(new Event(AUTH_EVENT));
}

export function clearStoredAuth(): void {
  window.sessionStorage.removeItem(AUTH_KEY);
  window.sessionStorage.removeItem(VERIFIER_KEY);
  window.sessionStorage.removeItem(STATE_KEY);
  window.sessionStorage.removeItem(CLIENT_ID_KEY);
  window.sessionStorage.removeItem(RETURN_TO_KEY);
  window.dispatchEvent(new Event(AUTH_EVENT));
}

async function preparePkce(clientId: string): Promise<{ state: string; challenge: string }> {
  const verifier = generateRandomString(48);
  const state = generateRandomString(24);
  window.sessionStorage.setItem(VERIFIER_KEY, verifier);
  window.sessionStorage.setItem(STATE_KEY, state);
  window.sessionStorage.setItem(CLIENT_ID_KEY, clientId);
  return { state, challenge: await createCodeChallenge(verifier) };
}

function authorizeParams(state: string, challenge: string, clientId: string) {
  return new URLSearchParams({
    response_type: "code",
    client_id: clientId,
    redirect_uri: redirectUri(),
    scope: WSO2_SCOPES,
    state,
    code_challenge: challenge,
    code_challenge_method: "S256",
    prompt: "login",
  });
}

export async function startRedirectLogin(audience: LoginAudience = "citizen"): Promise<void> {
  const { baseUrl, clientId } = requireWso2Config(audience);
  const { state, challenge } = await preparePkce(clientId);
  const params = authorizeParams(state, challenge, clientId);
  window.location.assign(`${baseUrl}/oauth2/authorize?${params.toString()}`);
}

async function fetchIdentityServer(url: string, init: RequestInit): Promise<Response> {
  try {
    return await fetch(url, init);
  } catch (err) {
    throw new Error(formatAuthError(err), { cause: err });
  }
}

async function exchangeCode(code: string): Promise<StoredAuth> {
  const { baseUrl, clientId: defaultClientId } = requireWso2Config();
  const clientId = window.sessionStorage.getItem(CLIENT_ID_KEY) || defaultClientId;
  const verifier = window.sessionStorage.getItem(VERIFIER_KEY);
  if (!verifier) {
    throw new Error("Sign-in session expired. Please start again.");
  }
  const response = await fetchIdentityServer(`${baseUrl}/oauth2/token`, {
    method: "POST",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded",
      "Accept-Language": "en-US,en;q=0.9",
    },
    body: new URLSearchParams({
      grant_type: "authorization_code",
      client_id: clientId,
      code,
      redirect_uri: redirectUri(),
      code_verifier: verifier,
    }).toString(),
  });
  const text = await response.text();
  let data: {
    access_token?: string;
    id_token?: string;
    error_description?: string;
    error?: string;
  } = {};
  try {
    data = text ? (JSON.parse(text) as typeof data) : {};
  } catch {
    data = {};
  }
  if (!response.ok || !data.access_token) {
    const rawReason = `${data.error ?? ""} ${data.error_description ?? ""}`.trim();
    throw new Error(
      formatAuthError(
        rawReason || formatHttpFallback(response.status, "identity server"),
        "Token exchange failed. Please sign in again.",
      ),
    );
  }
  window.sessionStorage.removeItem(VERIFIER_KEY);
  window.sessionStorage.removeItem(STATE_KEY);
  window.sessionStorage.removeItem(CLIENT_ID_KEY);
  const auth = buildAuthFromToken(data.access_token, data.id_token);
  saveStoredAuth(auth);
  return auth;
}

export function completeRedirectLogin(code: string, returnedState: string): Promise<StoredAuth> {
  const existing = pendingExchanges.get(code);
  if (existing) {
    return existing;
  }
  const expectedState = window.sessionStorage.getItem(STATE_KEY);
  const exchange =
    expectedState && expectedState === returnedState
      ? exchangeCode(code)
      : Promise.reject(new Error("Sign-in state did not match. Please start again."));
  const tracked = exchange.catch((err: unknown) => {
    pendingExchanges.delete(code);
    throw err;
  });
  pendingExchanges.set(code, tracked);
  return tracked;
}

async function readFlow(response: Response): Promise<FlowResponse> {
  const text = await response.text();
  let data: FlowResponse = {};
  try {
    data = text ? (JSON.parse(text) as FlowResponse) : {};
  } catch {
    data = {};
  }
  if (!response.ok) {
    const rawError = `${data.code ?? ""} ${data.description ?? data.message ?? ""}`.trim();
    throw new Error(
      formatAuthError(rawError || formatHttpFallback(response.status, "identity server")),
    );
  }
  return data;
}

async function toFlowResult(data: FlowResponse, fallbackAuthnUrl: string): Promise<FlowResult> {
  const code = data.authData?.code ?? data.code;
  if (data.flowStatus === "SUCCESS_COMPLETED" && code) {
    return { status: "done", auth: await exchangeCode(code) };
  }
  if (data.flowStatus === "FAIL_INCOMPLETE" || data.flowStatus === "FAILED_INCOMPLETE") {
    const stepMessage = data.nextStep?.messages?.find((item) => item.message || item.messageId);
    const reason = stepMessage
      ? formatAuthStepMessage(stepMessage)
      : formatAuthError(`${data.code ?? ""} ${data.description ?? data.message ?? ""}`.trim());
    throw new Error(reason);
  }
  if (!data.flowId || !data.nextStep) {
    const reason = `${data.code ?? ""} ${data.description ?? data.message ?? ""}`.trim();
    throw new Error(
      reason
        ? formatAuthError(reason)
        : "The identity server did not return a sign-in step. Please try again.",
    );
  }
  const authnLink = data.links?.find((link) => link.name === "authentication");
  return {
    status: "next",
    step: {
      flowId: data.flowId,
      stepType: data.nextStep.stepType,
      authenticators: data.nextStep.authenticators ?? [],
      messages: data.nextStep.messages ?? [],
      authnUrl: authnLink?.href ?? fallbackAuthnUrl,
    },
  };
}

export async function startNativeLogin(audience: LoginAudience = "citizen"): Promise<FlowResult> {
  const { baseUrl, clientId } = requireWso2Config(audience);
  const { state, challenge } = await preparePkce(clientId);
  const params = authorizeParams(state, challenge, clientId);
  params.set("response_mode", "direct");
  const response = await fetchIdentityServer(`${baseUrl}/oauth2/authorize`, {
    method: "POST",
    headers: {
      Accept: "application/json",
      "Accept-Language": "en-US,en;q=0.9",
      "Content-Type": "application/x-www-form-urlencoded",
    },
    body: params.toString(),
  });
  return toFlowResult(await readFlow(response), `${baseUrl}/oauth2/authn`);
}

export async function submitAuthenticator(
  step: AuthStep,
  authenticatorId: string,
  params?: Record<string, string>,
): Promise<FlowResult> {
  const response = await fetchIdentityServer(step.authnUrl, {
    method: "POST",
    headers: {
      Accept: "application/json",
      "Accept-Language": "en-US,en;q=0.9",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      flowId: step.flowId,
      selectedAuthenticator: params ? { authenticatorId, params } : { authenticatorId },
    }),
  });
  return toFlowResult(await readFlow(response), step.authnUrl);
}

export async function signInDemo(identity: { email?: string; nic?: string }): Promise<StoredAuth> {
  const result = await portal<{ access_token: string; name: string }>("/auth/demo-login", {
    body: identity,
  });
  const auth = buildAuthFromToken(result.access_token);
  saveStoredAuth({ ...auth, displayName: result.name });
  return auth;
}
