import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import {
  formatColomboDate,
  formatColomboDateTime,
  formatColomboTime,
  formatLkr,
} from "@/lib/format";
import {
  I18nContext,
  LOCALE_STORAGE_KEY,
  formatLocalizedAction,
  formatLocalizedStatus,
  isLocale,
  localizeApiError,
  localizeAuthError,
  localizeAuthStepMessage,
  translate,
  type I18nContextValue,
} from "@/lib/i18n/context";
import { type Locale } from "@/lib/i18n/types";

function readInitialLocale(): Locale {
  if (typeof window === "undefined") return "en";
  try {
    const stored = window.localStorage.getItem(LOCALE_STORAGE_KEY);
    if (isLocale(stored)) return stored;
  } catch {
    // Storage may be restricted; fall back to document language or English.
  }
  const htmlLang = document.documentElement.lang;
  return isLocale(htmlLang) ? htmlLang : "en";
}

function hasStoredLocale(): boolean {
  if (typeof window === "undefined") return false;
  try {
    return isLocale(window.localStorage.getItem(LOCALE_STORAGE_KEY));
  } catch {
    return false;
  }
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>(readInitialLocale);

  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);

  const setLocale = useCallback((next: Locale) => {
    setLocaleState(next);
    document.documentElement.lang = next;
    try {
      window.localStorage.setItem(LOCALE_STORAGE_KEY, next);
    } catch {
      // Storage may be restricted; DOM and React state still update cleanly.
    }
  }, []);

  const syncFromProfile = useCallback((preferred: string | null | undefined) => {
    if (!isLocale(preferred) || hasStoredLocale()) return;
    setLocaleState((current) => (current === preferred ? current : preferred));
  }, []);

  const value = useMemo<I18nContextValue>(
    () => ({
      locale,
      setLocale,
      syncFromProfile,
      t: (key, params) => translate(locale, key, params),
      formatDate: (isoOrDate) => formatColomboDate(isoOrDate, locale),
      formatTime: (iso) => formatColomboTime(iso, locale),
      formatDateTime: (iso) => formatColomboDateTime(iso, locale),
      formatCurrency: (amount) => formatLkr(amount, locale),
      formatStatus: (raw) => formatLocalizedStatus(locale, raw),
      formatAction: (action, fallbackWhat) => formatLocalizedAction(locale, action, fallbackWhat),
      localizeAuthError: (raw, fallbackKey) => localizeAuthError(locale, raw, fallbackKey),
      localizeAuthStepMessage: (message) => localizeAuthStepMessage(locale, message),
      localizeApiError: (error) => localizeApiError(locale, error),
    }),
    [locale, setLocale, syncFromProfile],
  );

  return <I18nContext value={value}>{children}</I18nContext>;
}
