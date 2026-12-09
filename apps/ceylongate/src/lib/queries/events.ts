import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { PORTAL_URL, portal } from "@/lib/api/client";
import { useAccessToken, useIdToken } from "./core";

const EVENT_INVALIDATIONS: Record<string, string[]> = {
  "task.done": ["tasks", "summary"],
  "state.changed": [
    "park",
    "park-slots",
    "train-status",
    "supervisor-trains",
    "command-history",
    "tasks",
    "summary",
    "load",
  ],
  "case.updated": [
    "cases",
    "case",
    "tasks",
    "summary",
    "wb-stats",
    "live-tasks",
    "overrides",
    "metrics",
  ],
  "suggestion.created": ["suggestions", "load", "tasks", "summary"],
  "suggestion.decided": ["suggestions", "load", "tasks", "summary"],
  "partner.applied": ["applications", "partners", "tasks"],
  "partner.approved": ["applications", "partners", "tasks", "consents"],
  "partner.revoked": ["applications", "partners", "tasks", "consents"],
  "policy.proposed": ["policies", "tasks", "summary"],
  "policy.approved": ["policies", "tasks", "summary"],
  "policy.effective": ["policies", "tasks", "summary"],
  "service.paused": ["services"],
  "service.resumed": ["services"],
  "staff.invited": ["staff"],
  "booking.created": [
    "metrics",
    "audit",
    "records",
    "summary",
    "supervisor-bookings",
    "load",
    "park-slots",
  ],
  "booking.cancelled": [
    "metrics",
    "audit",
    "records",
    "summary",
    "supervisor-bookings",
    "load",
    "park-slots",
  ],
  "meter.recorded": ["metrics", "summary"],
  "call.refused": ["metrics", "audit", "refusals", "summary"],
  "consent.granted": ["metrics", "audit", "consents", "summary"],
  "consent.denied": ["metrics", "audit", "consents", "summary"],
  "audit.appended": ["metrics", "audit", "verify", "summary"],
};

export function usePortalEvents(enabled: boolean): void {
  const token = useAccessToken();
  const idToken = useIdToken();
  const client = useQueryClient();

  useEffect(() => {
    if (!enabled || !token) return;
    let cancelled = false;
    let source: EventSource | null = null;
    let listeners: Array<[string, () => void]> = [];
    let retryTimer: number | null = null;
    let retryDelayMs = 2000;

    function detach(): void {
      if (!source) return;
      for (const [eventName, handler] of listeners) {
        source.removeEventListener(eventName, handler);
      }
      source.close();
      source = null;
      listeners = [];
    }

    function scheduleReconnect(): void {
      if (cancelled || retryTimer !== null) return;
      const delay = retryDelayMs;
      retryDelayMs = Math.min(retryDelayMs * 2, 10_000);
      retryTimer = window.setTimeout(() => {
        retryTimer = null;
        void connect();
      }, delay);
    }

    async function connect(): Promise<void> {
      try {
        const { ticket } = await portal<{ ticket: string; expires_in: number }>("/events/ticket", {
          method: "POST",
          token,
          idToken,
        });
        if (cancelled) return;
        const url = `${PORTAL_URL}/events?ticket=${encodeURIComponent(ticket)}`;
        const nextSource = new EventSource(url);
        source = nextSource;
        listeners = Object.entries(EVENT_INVALIDATIONS).map(([eventName, keys]) => {
          const handler = () => {
            for (const key of keys) {
              void client.invalidateQueries({ queryKey: ["portal", key] });
            }
          };
          nextSource.addEventListener(eventName, handler);
          return [eventName, handler];
        });
        nextSource.onopen = () => {
          retryDelayMs = 2000;
        };
        nextSource.onerror = () => {
          detach();
          scheduleReconnect();
        };
      } catch {
        scheduleReconnect();
      }
    }

    void connect();

    return () => {
      cancelled = true;
      if (retryTimer !== null) {
        window.clearTimeout(retryTimer);
        retryTimer = null;
      }
      detach();
    };
  }, [client, enabled, idToken, token]);
}
