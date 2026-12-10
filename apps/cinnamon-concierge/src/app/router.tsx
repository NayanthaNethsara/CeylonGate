import { createBrowserRouter, Navigate } from "react-router";
import { AppLayout } from "@/app/layout";
import { CallbackPage } from "@/views/callback-page";
import { ConciergePage } from "@/views/concierge-page";
import { FleetBookPage } from "@/views/fleet-book-page";
import { FleetFeedPage } from "@/views/fleet-feed-page";
import { FleetRideDetailPage } from "@/views/fleet-ride-detail-page";
import { FleetRidesPage } from "@/views/fleet-rides-page";
import { LoginPage } from "@/views/login-page";

export const router = createBrowserRouter([
  {
    path: "/",
    element: <AppLayout />,
    children: [
      { index: true, element: <ConciergePage /> },
      { path: "fleet", element: <FleetBookPage /> },
      { path: "fleet/rides", element: <FleetRidesPage /> },
      { path: "fleet/rides/:rideId", element: <FleetRideDetailPage /> },
      { path: "fleet/feed", element: <FleetFeedPage /> },
    ],
  },
  { path: "/login", element: <LoginPage /> },
  { path: "/api/auth/callback", element: <CallbackPage /> },
  { path: "*", element: <Navigate to="/" replace /> },
]);
