import { useSyncExternalStore } from "react";
import { MoonIcon, SunIcon } from "lucide-react";
import { Button } from "@/components/ui/button";

const THEME_KEY = "cg-theme";
const THEME_EVENT = "cg-theme-change";

type Theme = "light" | "dark";

function readTheme(): Theme {
  if (typeof window === "undefined") return "light";
  try {
    return window.localStorage.getItem(THEME_KEY) === "dark" ? "dark" : "light";
  } catch {
    return document.documentElement.classList.contains("dark") ? "dark" : "light";
  }
}

function subscribeTheme(callback: () => void) {
  const onStorage = (event: StorageEvent) => {
    if (event.key === null || event.key === THEME_KEY) {
      applyThemeToDom(readTheme());
      callback();
    }
  };
  window.addEventListener("storage", onStorage);
  window.addEventListener(THEME_EVENT, callback);
  return () => {
    window.removeEventListener("storage", onStorage);
    window.removeEventListener(THEME_EVENT, callback);
  };
}

function applyThemeToDom(theme: Theme) {
  document.documentElement.classList.toggle("dark", theme === "dark");
  document.querySelector('meta[name="color-scheme"]')?.setAttribute("content", theme);
}

function setStoredTheme(theme: Theme) {
  try {
    window.localStorage.setItem(THEME_KEY, theme);
  } catch {
    // Storage may be restricted; DOM update still applies for this session.
  }
  applyThemeToDom(theme);
  window.dispatchEvent(new Event(THEME_EVENT));
}

export function ThemeToggle({ showLabel = true }: { showLabel?: boolean } = {}) {
  const theme = useSyncExternalStore(subscribeTheme, readTheme, () => "light");
  const isDark = theme === "dark";

  return (
    <Button
      type="button"
      variant={showLabel ? "outline" : "ghost"}
      size={showLabel ? "sm" : "icon-sm"}
      aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"}
      aria-pressed={isDark}
      onClick={() => setStoredTheme(isDark ? "light" : "dark")}
      className={showLabel ? "px-2.5 text-foreground" : "text-muted-foreground"}
    >
      {isDark ? <SunIcon aria-hidden="true" /> : <MoonIcon aria-hidden="true" />}
      {showLabel && <span className="hidden sm:inline">{isDark ? "Light" : "Dark"}</span>}
    </Button>
  );
}
