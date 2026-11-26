import { createBrowserRouter, Navigate } from "react-router";
import { AssistantPage } from "@/views/citizen/assistant-page";
import { BookingsPage } from "@/views/citizen/bookings-page";
import { LoginPage } from "@/views/login/login-page";

export const router = createBrowserRouter([
  { path: "/", element: <Navigate to="/login" replace /> },
  { path: "/login", element: <LoginPage /> },
  { path: "/citizen", element: <AssistantPage /> },
  { path: "/citizen/bookings", element: <BookingsPage /> },
  { path: "*", element: <Navigate to="/login" replace /> },
]);
