import { ApiError, gatewayApi, portal, type Me, type PartnerMe } from "@/lib/api";
import { sanitizeReturnTo } from "@/lib/auth";

export type SessionIdentity =
  | { kind: "citizen"; me: Me; home: "/citizen/services" }
  | { kind: "staff"; me: Me; tools: string[]; home: string }
  | { kind: "partner"; partner: PartnerMe; home: "/partner" }
  | { kind: "unassigned" };

function staffHomePath(tools: string[]): string {
  if (tools.includes("partners")) return "/admin/partners";
  if (tools.includes("oversight")) return "/admin/oversight";
  if (tools.includes("staff")) return "/admin/staff";
  return "/staff";
}

export async function resolveSessionIdentity(
  token: string,
  idToken?: string | null,
): Promise<SessionIdentity> {
  let portalForbiddenError: ApiError | null = null;
  try {
    const me = await portal<Me>("/me", { token, idToken });
    if (me.kind === "citizen") {
      return { kind: "citizen", me, home: "/citizen/services" };
    }
    return { kind: "staff", me, tools: me.tools, home: staffHomePath(me.tools) };
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      throw error;
    }
    if (!(error instanceof ApiError && error.status === 403)) {
      throw error;
    }
    portalForbiddenError = error;
  }

  try {
    const partner = await gatewayApi<PartnerMe>("/partner/me", { token });
    return { kind: "partner", partner, home: "/partner" };
  } catch (partnerError) {
    if (partnerError instanceof ApiError && partnerError.status === 403) {
      if (
        portalForbiddenError &&
        /verified official account|suspended/i.test(portalForbiddenError.message)
      ) {
        throw portalForbiddenError;
      }
      return { kind: "unassigned" };
    }
    throw partnerError;
  }
}

export function canAccessRoute(identity: SessionIdentity, rawPath: string): boolean {
  if (identity.kind === "unassigned") {
    return false;
  }
  const pathname = (rawPath.split(/[?#]/)[0] || "/").replace(/\/+$/, "") || "/";

  if (
    pathname === "/citizen" ||
    pathname === "/citizen/assistant" ||
    pathname === "/citizen/book" ||
    pathname === "/citizen/services" ||
    pathname.startsWith("/citizen/services/") ||
    pathname === "/citizen/bookings" ||
    pathname === "/citizen/privacy" ||
    pathname === "/citizen/profile" ||
    pathname === "/citizen/settings"
  ) {
    return identity.kind === "citizen";
  }
  if (pathname === "/partner" || pathname === "/partner/keys") {
    return identity.kind === "partner";
  }
  if (identity.kind !== "staff") {
    return false;
  }

  const routeToolChecks: Record<string, (tools: string[]) => boolean> = {
    "/staff": (tools) => tools.includes("my_work"),
    "/staff/park": (tools) => tools.includes("park_ops"),
    "/staff/updates": (tools) => tools.includes("command_box"),
    "/staff/command": (tools) => tools.includes("command_box"),
    "/staff/workbench": (tools) => tools.includes("workbench") || tools.includes("permit_requests"),
    "/staff/capacity": (tools) => tools.includes("capacity"),
    "/staff/assist": (tools) => tools.includes("assist_citizen"),
    "/staff/activity": (tools) => tools.includes("my_activity"),
    "/admin/partners": (tools) => tools.includes("partners"),
    "/admin/staff": (tools) => tools.includes("staff"),
    "/admin/policies": (tools) => tools.includes("policies"),
    "/admin/oversight": (tools) => tools.includes("oversight"),
  };

  const allowed = routeToolChecks[pathname];
  return allowed ? allowed(identity.tools) : false;
}

export function isConsentPath(path: string): boolean {
  return path.startsWith("/consent/");
}

export function resolvePostLoginPath(
  identity: SessionIdentity,
  returnTo: string | null | undefined,
): string {
  if (identity.kind === "unassigned") {
    return "/login";
  }
  const safeReturnTo = sanitizeReturnTo(returnTo, "");
  if (safeReturnTo && canAccessRoute(identity, safeReturnTo)) {
    return safeReturnTo;
  }
  return identity.home;
}
