export interface ConciergeReply {
  reply: string;
  session_id: string;
  user_id: string;
}

const AGENT_B2B_URL = (process.env.NEXT_PUBLIC_AGENT_B2B_URL ?? "http://localhost:8002").replace(
  /\/+$/,
  "",
);

export async function sendConciergeMessage(
  token: string | null,
  message: string,
  sessionId?: string,
  userId = "guest-demo",
): Promise<ConciergeReply> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${AGENT_B2B_URL}/api/concierge/chat`, {
    method: "POST",
    headers,
    body: JSON.stringify({
      message,
      session_id: sessionId,
      user_id: userId,
    }),
  });
  const text = await response.text();
  const payload = text ? (JSON.parse(text) as Record<string, unknown>) : {};
  if (!response.ok) {
    const detail = typeof payload.detail === "string" ? payload.detail : `HTTP ${response.status}`;
    throw new Error(detail);
  }
  return payload as unknown as ConciergeReply;
}
