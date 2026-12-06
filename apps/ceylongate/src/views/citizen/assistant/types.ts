import type { CitizenSessionMessage, ConfirmedBooking, ProtocolTraceItem } from "@/lib/api";
import type { Locale } from "@/lib/i18n/types";

export type ChatEntry =
  | { kind: "turn"; question: string; reply: string; trace: ProtocolTraceItem[] }
  | { kind: "system"; content: string };

export type PlanOutcome =
  | { id: string; summary: string; kind: "booked"; result: ConfirmedBooking }
  | { id: string; summary: string; kind: "gone"; message: string };

export const TRACE_LABELS: Record<ProtocolTraceItem["kind"], string> = {
  a2a: "A2A",
  mcp_resource: "MCP",
  mcp_tool: "MCP",
  proposal: "Prepared",
};

export const STARTERS: { language: Locale; label: string; prompt: string }[] = [
  {
    language: "si",
    label: "සිංහල · ඇල්ල සහ යාල",
    prompt: "ලබන සති අන්තයේ අපි 4 දෙනාට මහනුවර සිට ඇල්ලට දුම්රිය ආසන සහ යාල සෆාරියක් බලන්න.",
  },
  {
    language: "ta",
    label: "தமிழ் · எல்லா & யால",
    prompt: "அடுத்த வாரம் கண்டி முதல் எல்லா ரயில் மற்றும் யால சஃபாரி கிடைக்குமா?",
  },
  {
    language: "en",
    label: "English · Train & Yala",
    prompt:
      "Find Kandy to Ella train seats for 4 citizens tomorrow and check which Yala blocks are open.",
  },
  {
    language: "en",
    label: "English · Group Safari (A2A)",
    prompt: "Request 3 safari jeeps at Yala Block 1 next Sunday for a family group.",
  },
];

export function messagesToEntries(messages: CitizenSessionMessage[]): ChatEntry[] {
  const result: ChatEntry[] = [];
  let pendingQuestion: string | null = null;
  for (const msg of messages) {
    if (msg.role === "user") {
      if (pendingQuestion !== null) {
        result.push({ kind: "turn", question: pendingQuestion, reply: "", trace: [] });
      }
      pendingQuestion = msg.content;
    } else if (msg.role === "assistant") {
      result.push({
        kind: "turn",
        question: pendingQuestion ?? "",
        reply: msg.content,
        trace: msg.tool_trace ?? [],
      });
      pendingQuestion = null;
    } else if (msg.role === "system") {
      result.push({ kind: "system", content: msg.content });
    }
  }
  return result;
}

export function bookingReference(
  result: ConfirmedBooking,
  formatCurrency: (n: number) => string,
): string {
  const permits = result.outcome?.permit_nos;
  const reference = result.pnr
    ? `PNR ${result.pnr}`
    : result.permit_no
      ? `Permit ${result.permit_no}`
      : permits && permits.length > 0
        ? `Permits ${permits.join(", ")}`
        : result.task_id
          ? `${result.state ?? "working"}`
          : (result.status ?? "OK");
  return result.fee_lkr === undefined
    ? reference
    : `${reference} · ${formatCurrency(result.fee_lkr)}`;
}
