import { createBrowserRouter, Navigate } from "react-router";
import { RequireAuth } from "@/components/require-auth";

export const router = createBrowserRouter([
  { path: "/", element: <Navigate to="/login" replace /> },
  {
    path: "/login",
    lazy: async () => ({ Component: (await import("@/views/login/login-page")).LoginPage }),
  },
  {
    path: "/api/auth/callback",
    lazy: async () => ({
      Component: (await import("@/views/auth/callback-page")).AuthCallbackPage,
    }),
  },
  {
    path: "/register",
    lazy: async () => ({
      Component: (await import("@/views/register/register-page")).RegisterPage,
    }),
  },
  {
    path: "/register/partner",
    lazy: async () => ({
      Component: (await import("@/views/register/partner-apply-page")).PartnerApplyPage,
    }),
  },
  {
    path: "/consent/:requestId",
    lazy: async () => ({ Component: (await import("@/views/consent/consent-page")).ConsentPage }),
  },
  {
    path: "/impact",
    lazy: async () => ({
      Component: (await import("@/views/public/impact-page")).PublicImpactPage,
    }),
  },
  {
    element: <RequireAuth />,
    children: [
      {
        path: "/citizen",
        element: <Navigate to="/citizen/services" replace />,
      },
      {
        path: "/citizen/assistant",
        lazy: async () => ({
          Component: (await import("@/views/citizen/assistant-page")).AssistantPage,
        }),
      },
      {
        path: "/citizen/book",
        element: <Navigate to="/citizen/services" replace />,
      },
      {
        path: "/citizen/services",
        lazy: async () => ({
          Component: (await import("@/views/citizen/services/services-page")).ServicesPage,
        }),
      },
      {
        path: "/citizen/services/railways",
        lazy: async () => ({
          Component: (await import("@/views/citizen/services/railways-page")).RailwaysServicePage,
        }),
      },
      {
        path: "/citizen/services/wildlife",
        lazy: async () => ({
          Component: (await import("@/views/citizen/services/wildlife-page")).WildlifeServicePage,
        }),
      },
      {
        path: "/citizen/profile",
        lazy: async () => ({
          Component: (await import("@/views/citizen/profile-page")).ProfilePage,
        }),
      },
      {
        path: "/citizen/settings",
        lazy: async () => ({
          Component: (await import("@/views/citizen/settings-page")).SettingsPage,
        }),
      },
      {
        path: "/citizen/bookings",
        lazy: async () => ({
          Component: (await import("@/views/citizen/bookings-page")).BookingsPage,
        }),
      },
      {
        path: "/citizen/privacy",
        lazy: async () => ({
          Component: (await import("@/views/citizen/privacy-page")).PrivacyPage,
        }),
      },
      {
        path: "/staff",
        lazy: async () => ({ Component: (await import("@/views/staff/my-work-page")).MyWorkPage }),
      },
      {
        path: "/staff/park",
        lazy: async () => ({
          Component: (await import("@/views/staff/park-operations-page")).ParkOperationsPage,
        }),
      },
      {
        path: "/staff/updates",
        lazy: async () => ({
          Component: (await import("@/views/staff/field-updates-page")).FieldUpdatesPage,
        }),
      },
      { path: "/staff/command", element: <Navigate to="/staff/updates" replace /> },
      {
        path: "/staff/workbench",
        lazy: async () => ({
          Component: (await import("@/views/staff/workbench-page")).WorkbenchPage,
        }),
      },
      {
        path: "/staff/capacity",
        lazy: async () => ({
          Component: (await import("@/views/staff/capacity-page")).CapacityPage,
        }),
      },
      {
        path: "/staff/activity",
        lazy: async () => ({
          Component: (await import("@/views/staff/my-activity-page")).MyActivityPage,
        }),
      },
      {
        path: "/staff/assist",
        lazy: async () => ({
          Component: (await import("@/views/staff/assist-citizen-page")).AssistCitizenPage,
        }),
      },
      { path: "/admin", element: <Navigate to="/admin/partners" replace /> },
      {
        path: "/admin/partners",
        lazy: async () => ({
          Component: (await import("@/views/admin/partners-page")).PartnersPage,
        }),
      },
      {
        path: "/admin/staff",
        lazy: async () => ({ Component: (await import("@/views/admin/staff-page")).StaffPage }),
      },
      {
        path: "/admin/policies",
        lazy: async () => ({
          Component: (await import("@/views/admin/policies-page")).PoliciesPage,
        }),
      },
      {
        path: "/admin/oversight",
        lazy: async () => ({
          Component: (await import("@/views/admin/oversight-page")).OversightPage,
        }),
      },
      {
        path: "/partner",
        lazy: async () => ({
          Component: (await import("@/views/partner/overview-page")).PartnerOverviewPage,
        }),
      },
      {
        path: "/partner/keys",
        lazy: async () => ({ Component: (await import("@/views/partner/keys-page")).KeysPage }),
      },
    ],
  },
  { path: "*", element: <Navigate to="/login" replace /> },
]);
