import { createContext, useContext, useState, type ReactNode } from "react";
import type { ProtocolTraceItem, TripStateResponse } from "@/lib/api";

export type ChatMessage = {
  role: "guest" | "concierge";
  text: string;
  toolTrace?: ProtocolTraceItem[];
};

interface ConciergeContextValue {
  input: string;
  setInput: (value: string) => void;
  sessionId: string | undefined;
  setSessionId: (value: string | undefined) => void;
  messages: ChatMessage[];
  setMessages: React.Dispatch<React.SetStateAction<ChatMessage[]>>;
  tripState: TripStateResponse | null;
  setTripState: React.Dispatch<React.SetStateAction<TripStateResponse | null>>;
  error: string | null;
  setError: (value: string | null) => void;
  resetTrip: () => void;
  openSignIn: () => void;
}

const ConciergeContext = createContext<ConciergeContextValue | null>(null);

export function ConciergeProvider({
  children,
  onOpenSignIn,
}: {
  children: ReactNode;
  onOpenSignIn: () => void;
}) {
  const [input, setInput] = useState("");
  const [sessionId, setSessionId] = useState<string>();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [tripState, setTripState] = useState<TripStateResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  function resetTrip() {
    setMessages([]);
    setSessionId(undefined);
    setTripState(null);
    setError(null);
  }

  return (
    <ConciergeContext.Provider
      value={{
        input,
        setInput,
        sessionId,
        setSessionId,
        messages,
        setMessages,
        tripState,
        setTripState,
        error,
        setError,
        resetTrip,
        openSignIn: onOpenSignIn,
      }}
    >
      {children}
    </ConciergeContext.Provider>
  );
}

export function useConcierge() {
  const ctx = useContext(ConciergeContext);
  if (!ctx) {
    throw new Error("useConcierge must be used within ConciergeProvider");
  }
  return ctx;
}
