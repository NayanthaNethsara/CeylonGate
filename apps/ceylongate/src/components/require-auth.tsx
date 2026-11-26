import { Navigate, Outlet, useLocation } from "react-router";
import { isWso2Configured, useStoredAuth } from "@/lib/auth";

export function RequireAuth() {
  const auth = useStoredAuth();
  const location = useLocation();

  if (isWso2Configured() && !auth) {
    const returnTo = encodeURIComponent(`${location.pathname}${location.search}`);
    return <Navigate to={`/login?returnTo=${returnTo}`} replace />;
  }
  return <Outlet />;
}
