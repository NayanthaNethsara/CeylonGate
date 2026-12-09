import { useMutation, useQuery } from "@tanstack/react-query";
import type {
  Application,
  AssistedReviewRow,
  AuditorMetrics,
  AuditRow,
  AuditTrace,
  Booking,
  ChainReport,
  ConsentLogRow,
  ImpactReport,
  PartnerRow,
  Policies,
  PolicyChange,
  RoleTable,
  ServiceEntry,
  SignedAuditBundle,
  StaffRow,
} from "@/lib/api/admin";
import { portal } from "@/lib/api/client";
import type { CaseSummary } from "@/lib/api/staff";
import { useAccessToken, useAction, useApi, useIdToken } from "./core";

export const useApplications = () => useApi<Application[]>(["applications"], "/admin/applications");
export const useApproveApplication = () =>
  useAction<{ id: string; scopes: string[]; rate_limit_per_min: number; agent_card_url?: string }>(
    ({ id, ...body }) => ({ path: `/admin/applications/${id}/approve`, body }),
    ["applications", "partners"],
  );
export const useRejectApplication = () =>
  useAction<{ id: string; note: string }>(
    ({ id, note }) => ({ path: `/admin/applications/${id}/reject`, body: { note } }),
    ["applications"],
  );
export const usePartners = () => useApi<PartnerRow[]>(["partners"], "/admin/partners");
export const usePartnerAccess = () =>
  useAction<{ id: string; action: "revoke" | "reinstate" }>(
    ({ id, action }) => ({ path: `/admin/partners/${id}/${action}` }),
    ["partners"],
  );

export const useStaffList = (department: string, search: string) => {
  const params = new URLSearchParams();
  if (department !== "all") params.set("department", department);
  if (search) params.set("search", search);
  return useApi<StaffRow[]>(["staff", department, search], `/admin/staff?${params.toString()}`);
};
export const useRoles = () => useApi<RoleTable>(["roles"], "/admin/roles", "portal", "reference");
export const useInviteStaff = () =>
  useAction<{ name: string; email: string; office_id: string; role: string }, StaffRow>(
    (body) => ({ path: "/admin/staff", body }),
    ["staff"],
  );
export const useUpdateStaff = () =>
  useAction<{ id: string; status?: string; role?: string; office_id?: string }, StaffRow>(
    ({ id, ...body }) => ({ path: `/admin/staff/${id}`, body, method: "PATCH" }),
    ["staff"],
  );

export const usePolicies = () =>
  useApi<Policies>(["policies"], "/admin/policies", "portal", "reference");
export const useProposeChange = () =>
  useAction<
    { key: string; new_value: number; effective_from: string; reason: string },
    PolicyChange
  >((body) => ({ path: "/admin/policies/changes", body }), ["policies"]);
export const useDecideChange = () =>
  useAction<{ id: string; decision: "approve" | "send-back" }>(
    ({ id, decision }) => ({ path: `/admin/policies/changes/${id}/${decision}` }),
    ["policies", "tasks"],
  );
export const useServices = () =>
  useApi<ServiceEntry[]>(["services"], "/admin/services", "portal", "reference");
export const useSwitchService = () =>
  useAction<{ id: string; state: "enable" | "disable"; reason: string }>(
    ({ id, state, reason }) => ({ path: `/admin/services/${id}/${state}`, body: { reason } }),
    ["services"],
  );

export const useAuditorMetrics = (period: string) =>
  useApi<AuditorMetrics>(["metrics", period], `/auditor/metrics?period=${period}`);
export const useAudit = () => useApi<AuditRow[]>(["audit"], "/auditor/audit?limit=15");
/** The signed-in officer's own audited actions (the portal scopes them to the officer). */
export const useMyActivity = () => useApi<AuditRow[]>(["my-activity"], "/auditor/audit?limit=100");
export const useRefusals = () => useApi<AuditRow[]>(["refusals"], "/auditor/refusals?limit=10");
export const useVerify = () => useApi<ChainReport>(["verify"], "/auditor/verify");
export const useAuditTrace = (traceId: string | null) =>
  useApi<AuditTrace>(["audit-trace", traceId ?? ""], traceId ? `/auditor/trace/${traceId}` : null);
export const useExportAuditBundle = () => {
  const token = useAccessToken();
  const idToken = useIdToken();
  return useMutation({
    mutationFn: (params?: { refusedOnly?: boolean; limit?: number }) => {
      const qs = new URLSearchParams();
      if (params?.limit) qs.set("limit", String(params.limit));
      if (params?.refusedOnly) qs.set("refused_only", "true");
      const query = qs.toString();
      return portal<SignedAuditBundle>(query ? `/auditor/export?${query}` : "/auditor/export", {
        token,
        idToken,
      });
    },
  });
};
export const useConsentLog = () => useApi<ConsentLogRow[]>(["consents"], "/auditor/consents");
export const useOverrides = () => useApi<CaseSummary[]>(["overrides"], "/auditor/overrides");
export const useLiveTasks = () =>
  useApi<CaseSummary[]>(["live-tasks"], "/auditor/tasks", "portal", "live");
export const useRecords = () => useApi<Booking[]>(["records"], "/auditor/records");
export const useAuditorImpact = () => useApi<ImpactReport>(["auditor-impact"], "/auditor/impact");
export const useAssistedReviews = () =>
  useApi<AssistedReviewRow[]>(["assisted-reviews"], "/auditor/assisted-reviews");
export const usePublicImpact = () =>
  useQuery({
    queryKey: ["portal", "public-impact"],
    queryFn: () => portal<ImpactReport>("/impact", { token: null }),
    staleTime: 30_000,
  });
