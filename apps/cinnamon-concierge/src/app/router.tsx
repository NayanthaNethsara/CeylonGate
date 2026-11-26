import { createBrowserRouter, Navigate } from "react-router";
import { CallbackPage } from "@/views/callback-page";
import { ConciergePage } from "@/views/concierge-page";

export const router = createBrowserRouter([
  { path: "/", element: <ConciergePage /> },
  { path: "/api/auth/callback", element: <CallbackPage /> },
  { path: "*", element: <Navigate to="/" replace /> },
]);
