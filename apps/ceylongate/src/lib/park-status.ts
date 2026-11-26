import type { KeyValue } from "@/components/section-card";
import type { ParkBlock } from "@/lib/api";

function describeReopening(reopensAt: string | null): string {
  if (!reopensAt) {
    return "";
  }
  const date = new Date(reopensAt);
  return Number.isNaN(date.getTime())
    ? ` · reopens ${reopensAt}`
    : ` until ${date.toLocaleDateString()}`;
}

export function parkBlockRows(blocks: ParkBlock[]): KeyValue[] {
  return blocks.map((block) => {
    const open = block.status.toUpperCase() === "OPEN";
    return {
      label: block.block_code.replace("-", " block "),
      value: open
        ? "Open"
        : `Closed${block.reason ? ` · ${block.reason}` : ""}${describeReopening(block.reopens_at)}`,
      tone: open ? "primary" : "problem",
    };
  });
}
