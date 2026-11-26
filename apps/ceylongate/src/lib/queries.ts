import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  fetchAuditLogs,
  fetchGovernanceMetrics,
  fetchIssuedRecords,
  fetchTrains,
  fetchYalaBlocks,
  publishOfficerUpdate,
  sendCitizenAssist,
} from "@/lib/api";
import { useStoredAuth } from "@/lib/auth";

const LIVE_REFRESH_MS = 15_000;

export function useAccessToken(): string | null {
  return useStoredAuth()?.accessToken ?? null;
}

export function useYalaBlocks() {
  return useQuery({
    queryKey: ["parks", "yala"],
    queryFn: fetchYalaBlocks,
    refetchInterval: LIVE_REFRESH_MS,
  });
}

export function useTrains() {
  return useQuery({ queryKey: ["trains"], queryFn: fetchTrains, refetchInterval: LIVE_REFRESH_MS });
}

export function useGovernanceMetrics() {
  const token = useAccessToken();
  return useQuery({
    queryKey: ["metrics", token],
    queryFn: () => fetchGovernanceMetrics(token!),
    enabled: Boolean(token),
    refetchInterval: LIVE_REFRESH_MS,
  });
}

export function useAuditLogs(limit = 20) {
  const token = useAccessToken();
  return useQuery({
    queryKey: ["audit", token, limit],
    queryFn: () => fetchAuditLogs(token!, limit),
    enabled: Boolean(token),
    refetchInterval: LIVE_REFRESH_MS,
  });
}

export function useIssuedRecords(limit = 10) {
  const token = useAccessToken();
  return useQuery({
    queryKey: ["records", token, limit],
    queryFn: () => fetchIssuedRecords(token!, limit),
    enabled: Boolean(token),
    refetchInterval: LIVE_REFRESH_MS,
  });
}

export function usePublishOfficerUpdate() {
  const token = useAccessToken();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (message: string) => publishOfficerUpdate(token!, message),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["parks"] }),
  });
}

export function useCitizenAssist() {
  const token = useAccessToken();
  return useMutation({
    mutationFn: (payload: { message: string; session_id?: string }) =>
      sendCitizenAssist(token!, payload),
  });
}
