import type { KeyValue } from "@/components/section-card";
import type { ParkBlock } from "@/lib/api";

export function parkBlockRows(blocks: ParkBlock[]): KeyValue[] {
  return blocks.map((block) => {
    const open = block.status === "open";
    const scheduled = open && block.closed_to;
    return {
      label: block.name,
      value: open
        ? scheduled
          ? `Open · closure planned ${block.closed_from} to ${block.closed_to}`
          : "Open"
        : `Closed until ${block.closed_to ?? "further notice"}${block.reason ? ` · ${block.reason}` : ""}`,
      tone: open && !scheduled ? "primary" : "problem",
    };
  });
}
