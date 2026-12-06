import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { gatewayApi, portal } from "@/lib/api/client";
import { useStoredAuth } from "@/lib/auth";
import { resolveSessionIdentity } from "@/lib/session";

const REFRESH_MS = 15_000;
export type Target = "portal" | "gateway";

export function useAccessToken(): string | null {
  return useStoredAuth()?.accessToken ?? null;
}

export function useIdToken(): string | null {
  return useStoredAuth()?.idToken ?? null;
}

export function useSessionIdentity() {
  const token = useAccessToken();
  const idToken = useIdToken();
  return useQuery({
    queryKey: ["session-identity", token, idToken],
    queryFn: () => resolveSessionIdentity(token ?? "", idToken),
    enabled: Boolean(token),
    retry: false,
    staleTime: 30_000,
  });
}

function call<T>(
  target: Target,
  path: string,
  token: string | null,
  idToken: string | null,
  method?: string,
  body?: unknown,
) {
  const options = { token, idToken: target === "portal" ? idToken : undefined, method, body };
  return target === "portal" ? portal<T>(path, options) : gatewayApi<T>(path, options);
}

export function useApi<T>(key: unknown[], path: string | null, target: Target = "portal") {
  const token = useAccessToken();
  const idToken = useIdToken();
  return useQuery({
    queryKey: [target, ...key, token, target === "portal" ? idToken : null],
    queryFn: () => call<T>(target, path ?? "", token, idToken),
    enabled: Boolean(token && path),
    refetchInterval: REFRESH_MS,
  });
}

export function useAction<TInput, TResult = unknown>(
  build: (input: TInput) => { path: string; body?: unknown; method?: string },
  refresh: string[],
  target: Target = "portal",
) {
  const token = useAccessToken();
  const idToken = useIdToken();
  const client = useQueryClient();
  return useMutation({
    mutationFn: (input: TInput) => {
      const { path, body, method } = build(input);
      return call<TResult>(target, path, token, idToken, method ?? "POST", body);
    },
    onSuccess: () =>
      Promise.all(refresh.map((key) => client.invalidateQueries({ queryKey: [target, key] }))),
  });
}
