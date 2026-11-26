import type { KeyValue } from "@/components/section-card";
import type { ParkBlock } from "@/lib/api";

export function parkBlockRows(blocks: ParkBlock[]): KeyValue[] {
  return blocks.map((block) => {
    const open = block.status.toUpperCase() === "OPEN";
    const until = block.reopens_at
      ? ` until ${new Date(block.reopens_at).toLocaleDateString()}`
      : "";
    return {
      label: block.block_code.replace("-", " block "),
      value: open ? "Open" : `Closed${until}${block.reason ? ` · ${block.reason}` : ""}`,
      tone: open ? "primary" : "problem",
    };
  });
}
