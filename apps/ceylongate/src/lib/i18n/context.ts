import { createContext, useContext } from "react";
import {
  extractApiError,
  resolveAuthErrorKey,
  resolveAuthStepErrorKey,
  resolveHttpErrorKey,
} from "@/lib/errors";
import {
  formatColomboDate,
  formatColomboDateTime,
  formatColomboTime,
  formatLkr,
} from "@/lib/format";
import { en } from "@/lib/i18n/locales/en";
import { si } from "@/lib/i18n/locales/si";
import { ta } from "@/lib/i18n/locales/ta";
import { type Locale, type TranslationKey, type TranslationParams } from "@/lib/i18n/types";

export const LOCALE_STORAGE_KEY = "cg-locale";

const DICTIONARIES: Record<Locale, Record<TranslationKey, string>> = {
  en,
  si,
  ta,
};

export function isLocale(value: unknown): value is Locale {
  return value === "en" || value === "si" || value === "ta";
}

export function translate(locale: Locale, key: TranslationKey, params?: TranslationParams): string {
  const dict = DICTIONARIES[locale] ?? en;
  const template = dict[key] ?? en[key] ?? key;
  if (!params) return template;
  return template.replace(/\{(\w+)\}/g, (_match, name: string) =>
    params[name] !== undefined ? String(params[name]) : `{${name}}`,
  );
}

export function formatLocalizedStatus(locale: Locale, raw: string | null | undefined): string {
  if (!raw) return "";
  const normalized = raw.trim().toLowerCase().replace(/\s+/g, "_");
  const candidate = `status.${normalized}` as TranslationKey;
  if (candidate in en) {
    return translate(locale, candidate);
  }
  return raw;
}

export function formatLocalizedAction(
  locale: Locale,
  action: string | null | undefined,
  fallbackWhat: string,
): string {
  if (!action) return fallbackWhat;
  const candidate = `audit.${action.trim()}` as TranslationKey;
  if (candidate in en) {
    return translate(locale, candidate);
  }
  return fallbackWhat;
}

export function localizeAuthError(
  locale: Locale,
  raw: unknown,
  fallbackKey: TranslationKey = "errors.auth.default",
): string {
  const key = resolveAuthErrorKey(raw);
  if (key === "errors.auth.default") {
    return translate(locale, fallbackKey);
  }
  if (key) {
    return translate(locale, key);
  }
  const text =
    raw instanceof Error ? raw.message.trim() : typeof raw === "string" ? raw.trim() : "";
  return text || translate(locale, fallbackKey);
}

export function localizeAuthStepMessage(
  locale: Locale,
  message: { messageId?: string; message?: string },
): string {
  const key = resolveAuthStepErrorKey(message);
  if (key) {
    return translate(locale, key);
  }
  return localizeAuthError(locale, message.message || message.messageId);
}

export function localizeApiError(locale: Locale, error: unknown): string {
  if (!error) return translate(locale, "errors.http.generic");
  if (typeof error === "object" && "status" in error && "message" in error) {
    const err = error as { status: number; message: string; code?: string };
    const httpKey = resolveHttpErrorKey(err.status);
    if (!err.message || err.code === "HTTP_ERROR") {
      return translate(locale, httpKey);
    }
    return err.message;
  }
  if (error instanceof Error) {
    return error.message || translate(locale, "errors.http.generic");
  }
  const parsed = extractApiError(null, "", 0);
  return parsed.message;
}

export type I18nContextValue = {
  locale: Locale;
  setLocale: (next: Locale) => void;
  syncFromProfile: (preferred: string | null | undefined) => void;
  t: (key: TranslationKey, params?: TranslationParams) => string;
  formatDate: (isoOrDate: string | null | undefined) => string;
  formatTime: (iso: string | null | undefined) => string;
  formatDateTime: (iso: string | null | undefined) => string;
  formatCurrency: (amount: number) => string;
  formatStatus: (raw: string | null | undefined) => string;
  formatAction: (action: string | null | undefined, fallbackWhat: string) => string;
  localizeAuthError: (raw: unknown, fallbackKey?: TranslationKey) => string;
  localizeAuthStepMessage: (message: { messageId?: string; message?: string }) => string;
  localizeApiError: (error: unknown) => string;
};

const defaultValue: I18nContextValue = {
  locale: "en",
  setLocale: () => {},
  syncFromProfile: () => {},
  t: (key, params) => translate("en", key, params),
  formatDate: (isoOrDate) => formatColomboDate(isoOrDate, "en"),
  formatTime: (iso) => formatColomboTime(iso, "en"),
  formatDateTime: (iso) => formatColomboDateTime(iso, "en"),
  formatCurrency: (amount) => formatLkr(amount, "en"),
  formatStatus: (raw) => formatLocalizedStatus("en", raw),
  formatAction: (action, fallbackWhat) => formatLocalizedAction("en", action, fallbackWhat),
  localizeAuthError: (raw, fallbackKey) => localizeAuthError("en", raw, fallbackKey),
  localizeAuthStepMessage: (message) => localizeAuthStepMessage("en", message),
  localizeApiError: (error) => localizeApiError("en", error),
};

export const I18nContext = createContext<I18nContextValue>(defaultValue);

export function useI18n(): I18nContextValue {
  return useContext(I18nContext);
}
