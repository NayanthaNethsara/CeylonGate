"use client";

import { useEffect, useSyncExternalStore } from "react";
import { Moon, Sun } from "lucide-react";

const STORAGE_KEY = "color-scheme";
const THEME_EVENT = "ceylongate-theme-change";

function subscribeTheme(callback: () => void): () => void {
  const mediaQuery = window.matchMedia("(prefers-color-scheme: dark)");
  window.addEventListener("storage", callback);
  window.addEventListener(THEME_EVENT, callback);
  mediaQuery.addEventListener("change", callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(THEME_EVENT, callback);
    mediaQuery.removeEventListener("change", callback);
  };
}

function getRenderedThemeSnapshot(): "light" | "dark" {
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    if (stored === "light" || stored === "dark") {
      return stored;
    }
  } catch {
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function syncMetaColorScheme(): void {
  const meta = document.querySelector('meta[name="color-scheme"]');
  if (!(meta instanceof HTMLMetaElement)) {
    return;
  }
  let stored: string | null = null;
  try {
    stored = window.localStorage.getItem(STORAGE_KEY);
  } catch {
    stored = null;
  }
  meta.content = stored === "light" || stored === "dark" ? stored : "light dark";
}

export function ThemeToggle() {
  const renderedTheme = useSyncExternalStore(
    subscribeTheme,
    getRenderedThemeSnapshot,
    () => "light",
  );

  useEffect(() => {
    syncMetaColorScheme();
    window.addEventListener("storage", syncMetaColorScheme);
    return () => {
      window.removeEventListener("storage", syncMetaColorScheme);
    };
  }, []);

  function handleToggle() {
    const current = getRenderedThemeSnapshot();
    const target = current === "dark" ? "light" : "dark";
    const systemTheme = window.matchMedia("(prefers-color-scheme: dark)").matches
      ? "dark"
      : "light";

    try {
      if (target === systemTheme) {
        window.localStorage.removeItem(STORAGE_KEY);
      } else {
        window.localStorage.setItem(STORAGE_KEY, target);
      }
    } catch {
      void target;
    }

    const meta = document.querySelector('meta[name="color-scheme"]');
    if (meta instanceof HTMLMetaElement) {
      meta.content = target === systemTheme ? "light dark" : target;
    }
    window.dispatchEvent(new Event(THEME_EVENT));
  }

  const label = renderedTheme === "dark" ? "Switch to light theme" : "Switch to dark theme";

  return (
    <button
      type="button"
      onClick={handleToggle}
      aria-label={label}
      title={label}
      className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-border bg-surface text-muted-foreground transition-colors hover:bg-surface-elevated hover:text-foreground"
    >
      {renderedTheme === "dark" ? (
        <Sun aria-hidden="true" className="h-4 w-4" />
      ) : (
        <Moon aria-hidden="true" className="h-4 w-4" />
      )}
    </button>
  );
}
