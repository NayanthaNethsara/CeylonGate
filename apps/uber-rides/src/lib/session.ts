import { useSyncExternalStore } from "react";

const TOKEN_KEY = "uber-rider-token";
const SESSION_EVENT = "uber-session-change";

function readToken(): string | null {
  try {
    return window.localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string | null) {
  try {
    if (token) {
      window.localStorage.setItem(TOKEN_KEY, token);
    } else {
      window.localStorage.removeItem(TOKEN_KEY);
    }
  } catch {
    return;
  } finally {
    window.dispatchEvent(new Event(SESSION_EVENT));
  }
}

function subscribe(callback: () => void) {
  window.addEventListener(SESSION_EVENT, callback);
  window.addEventListener("storage", callback);
  return () => {
    window.removeEventListener(SESSION_EVENT, callback);
    window.removeEventListener("storage", callback);
  };
}

export function useToken(): string | null {
  return useSyncExternalStore(subscribe, readToken, () => null);
}

export const POLL_MS = 5000;

export function formatLkr(value: number) {
  return `LKR ${value.toLocaleString("en-LK")}`;
}

export function partnerName(partner: string) {
  return partner
    .split("-")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

export const STATUS_STYLES: Record<"scheduled" | "rescheduled" | "cancelled", string> = {
  scheduled: "text-success",
  rescheduled: "text-warning",
  cancelled: "text-destructive",
};
