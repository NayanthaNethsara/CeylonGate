import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { gatewayApi, portal } from "@/lib/api/client";
import { useStoredAuth } from "@/lib/auth";
import { resolveSessionIdentity } from "@/lib/session";

export type Target = "portal" | "gateway";

/**
 * How fresh a query must be. Only "live" data polls, and TanStack Query pauses
 * polling while the tab is hidden, so idle tabs cost nothing. Everything else
 * refreshes on mount and when the user returns to the tab, once it is stale.
 *
 * - reference: rarely changes (profile, park list, roles). Fresh for 10 min.
 * - normal:    lists the user is looking at (bookings, history). Fresh for 30 s.
 * - live:      work queues and alerts that change without the user acting.
 *              Polled every 30 s while visible.
 */
export type Freshness = "reference" | "normal" | "live";

const FRESHNESS: Record<Freshness, { staleTime: number; refetchInterval: number | false }> = {
  reference: { staleTime: 10 * 60_000, refetchInterval: false },
  normal: { staleTime: 30_000, refetchInterval: false },
  live: { staleTime: 15_000, refetchInterval: 30_000 },
};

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

export function useApi<T>(
  key: unknown[],
  path: string | null,
  target: Target = "portal",
  freshness: Freshness = "normal",
) {
  const token = useAccessToken();
  const idToken = useIdToken();
  return useQuery({
    queryKey: [target, ...key, token, target === "portal" ? idToken : null],
    queryFn: () => call<T>(target, path ?? "", token, idToken),
    enabled: Boolean(token && path),
    ...FRESHNESS[freshness],
  });
}

/**
 * Cursor-paged list ("load older"). `path(cursor)` builds the URL for a page;
 * `nextCursor(page)` returns the cursor for the next page, or null at the end.
 */
export function useApiPages<TPage>(
  key: unknown[],
  path: (cursor: number | null) => string,
  nextCursor: (page: TPage) => number | null,
  freshness: Freshness = "normal",
) {
  const token = useAccessToken();
  const idToken = useIdToken();
  return useInfiniteQuery({
    queryKey: ["portal", ...key, token, idToken],
    queryFn: ({ pageParam }) => call<TPage>("portal", path(pageParam), token, idToken),
    initialPageParam: null as number | null,
    getNextPageParam: (page) => nextCursor(page) ?? undefined,
    enabled: Boolean(token),
    staleTime: FRESHNESS[freshness].staleTime,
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
