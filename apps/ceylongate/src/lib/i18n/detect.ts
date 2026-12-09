import type { Locale } from "./types";

/** Which language a piece of text is written in, read from its script. Latin script counts as English. */
export function detectLocale(text: string): Locale {
  let sinhala = 0;
  let tamil = 0;
  for (const char of text) {
    const code = char.codePointAt(0) ?? 0;
    if (code >= 0x0d80 && code <= 0x0dff) sinhala += 1;
    else if (code >= 0x0b80 && code <= 0x0bff) tamil += 1;
  }
  if (sinhala === 0 && tamil === 0) return "en";
  return sinhala >= tamil ? "si" : "ta";
}
