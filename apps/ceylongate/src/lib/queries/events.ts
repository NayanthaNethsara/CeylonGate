import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { PORTAL_URL } from "@/lib/api/client";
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
    const params = new URLSearchParams({ access_token: token });
    if (idToken) params.set("id_token", idToken);
    const url = `${PORTAL_URL}/events?${params.toString()}`;
    const source = new EventSource(url);
    const listeners: Array<[string, () => void]> = Object.entries(EVENT_INVALIDATIONS).map(
      ([eventName, keys]) => {
        const handler = () => {
          for (const key of keys) {
            void client.invalidateQueries({ queryKey: ["portal", key] });
          }
        };
        source.addEventListener(eventName, handler);
        return [eventName, handler];
      },
    );
    return () => {
      for (const [eventName, handler] of listeners) {
        source.removeEventListener(eventName, handler);
      }
      source.close();
    };
  }, [client, enabled, idToken, token]);
}
