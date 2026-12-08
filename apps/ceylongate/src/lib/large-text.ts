import { useSyncExternalStore } from "react";

const LARGE_TEXT_KEY = "cg-large-text";
const LARGE_TEXT_EVENT = "cg-large-text-change";

function readLargeText(): boolean {
  try {
    return window.localStorage.getItem(LARGE_TEXT_KEY) === "1";
  } catch {
    return false;
  }
}

function subscribe(callback: () => void) {
  const onStorage = (event: StorageEvent) => {
    if (event.key === null || event.key === LARGE_TEXT_KEY) callback();
  };
  window.addEventListener("storage", onStorage);
  window.addEventListener(LARGE_TEXT_EVENT, callback);
  return () => {
    window.removeEventListener("storage", onStorage);
    window.removeEventListener(LARGE_TEXT_EVENT, callback);
  };
}

export function setLargeText(enabled: boolean) {
  try {
    window.localStorage.setItem(LARGE_TEXT_KEY, enabled ? "1" : "0");
  } catch {
    // Storage may be restricted; the event still updates this tab.
  }
  window.dispatchEvent(new Event(LARGE_TEXT_EVENT));
}

/** Citizen "larger text" preference, stored per device. */
export function useLargeText(): boolean {
  return useSyncExternalStore(subscribe, readLargeText, () => false);
}
