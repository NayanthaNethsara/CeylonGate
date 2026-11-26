import { createBrowserRouter, Navigate } from "react-router";
import { LoginPage } from "@/views/login/login-page";

export const router = createBrowserRouter([
  { path: "/", element: <Navigate to="/login" replace /> },
  { path: "/login", element: <LoginPage /> },
  { path: "*", element: <Navigate to="/login" replace /> },
]);
