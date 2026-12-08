import { useMutation } from "@tanstack/react-query";
import { gatewayApi } from "@/lib/api/client";
import type {
  BillingLine,
  ConsentView,
  Credential,
  PartnerApplicationIn,
  PartnerApplicationOut,
  PartnerMe,
  PartnerServiceEntry,
  PartnerTask,
  PartnerUsage,
  Webhook,
  WebhookDelivery,
} from "@/lib/api/partner";
import { useAction, useApi } from "./core";

export const usePartnerMe = () =>
  useApi<PartnerMe>(["partner-me"], "/partner/me", "gateway", "reference");
export const usePartnerUsage = () => useApi<PartnerUsage>(["usage"], "/partner/usage", "gateway");
export const usePartnerBilling = () =>
  useApi<BillingLine[]>(["billing"], "/partner/billing", "gateway");
export const usePartnerTasks = () =>
  useApi<PartnerTask[]>(["partner-tasks"], "/partner/tasks", "gateway", "live");
export const usePartnerServices = () =>
  useApi<PartnerServiceEntry[]>(["partner-services"], "/partner/services", "gateway", "reference");
export const useCredentials = () =>
  useApi<Credential[]>(["credentials"], "/partner/credentials", "gateway");
export const useWebhook = () => useApi<Webhook>(["webhook"], "/partner/webhook", "gateway");
export const useWebhookDeliveries = () =>
  useApi<WebhookDelivery[]>(["webhook-deliveries"], "/partner/webhook/deliveries", "gateway");
export const useUpdateWebhook = () =>
  useAction<{ webhook_url: string; events: string[] }, Webhook>(
    (body) => ({ path: "/partner/webhook", method: "PUT", body }),
    ["webhook"],
    "gateway",
  );
export const useKeyActivity = () =>
  useApi<{ ts: string; action: string; resource: string }[]>(
    ["activity"],
    "/partner/activity",
    "gateway",
  );
export const useCreateCredential = () =>
  useAction<
    {
      name: string;
      scopes: string[];
      environment: string;
      expires_in_days: number;
      ip_allowlist: string[];
    },
    { credential: Credential; client_secret: string }
  >((body) => ({ path: "/partner/credentials", body }), ["credentials", "activity"], "gateway");
export const useCredentialAction = () =>
  useAction<
    { id: string; action: "rotate" | "revoke" },
    { credential: Credential; client_secret?: string }
  >(
    ({ id, action }) => ({ path: `/partner/credentials/${id}/${action}` }),
    ["credentials", "activity"],
    "gateway",
  );
export const useTestWebhook = () =>
  useAction<void, WebhookDelivery>(
    () => ({ path: "/partner/webhook/test" }),
    ["webhook-deliveries"],
    "gateway",
  );
export const useRetryWebhookDelivery = () =>
  useAction<{ id: string }, WebhookDelivery>(
    ({ id }) => ({ path: `/partner/webhook/deliveries/${id}/retry` }),
    ["webhook-deliveries"],
    "gateway",
  );

export const useApplyPartner = () =>
  useMutation({
    mutationFn: (body: PartnerApplicationIn) =>
      gatewayApi<PartnerApplicationOut>("/partners/applications", { body }),
  });

export const useConsentRequest = (id: string | undefined) =>
  useApi<ConsentView>(["consent", id], id ? `/consents/requests/${id}` : null, "gateway", "live");
export const useAnswerConsent = () =>
  useAction<{ id: string; answer: "approve" | "deny" }, ConsentView>(
    ({ id, answer }) => ({ path: `/consents/requests/${id}/${answer}` }),
    ["consent"],
    "gateway",
  );
