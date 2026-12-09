import type { CitizenCompanion } from "@/lib/api";
import { maskNic } from "@/lib/format";

/** Sri Lankan NIC: old format (9 digits + V/X) or new format (12 digits). */
export const NIC_PATTERN = /^(\d{9}[VvXx]|\d{12})$/;

export function normalizeNic(raw: string): string {
  return raw.replace(/\s+/g, "").toUpperCase();
}

/** The citizen's own label for a companion, or the masked NIC when they gave none. */
export function companionLabel(companion: CitizenCompanion): string {
  return companion.name || companion.relation || maskNic(companion.nic_no);
}
