import type { en } from "@/lib/i18n/locales/en";

export type Locale = "en" | "si" | "ta";

export const SUPPORTED_LOCALES: readonly Locale[] = ["si", "ta", "en"];

export const LOCALE_META: Record<Locale, { label: string; bcp47: string; speechLang: string }> = {
  si: { label: "සිංහල", bcp47: "si-LK", speechLang: "si-LK" },
  ta: { label: "தமிழ்", bcp47: "ta-LK", speechLang: "ta-LK" },
  en: { label: "EN", bcp47: "en-GB", speechLang: "en-US" },
};

export type TranslationKey = keyof typeof en;
export type TranslationParams = Record<string, string | number>;
