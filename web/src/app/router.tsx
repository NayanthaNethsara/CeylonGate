import { createBrowserRouter, Navigate } from "react-router";
import { AssistantPage } from "@/views/citizen/assistant-page";
import { BookingsPage } from "@/views/citizen/bookings-page";
import { LoginPage } from "@/views/login/login-page";
import { CapacityPage } from "@/views/staff/capacity-page";
import { CommandBoxPage } from "@/views/staff/command-box-page";
import { MyWorkPage } from "@/views/staff/my-work-page";
import { WorkbenchPage } from "@/views/staff/workbench-page";

export const router = createBrowserRouter([
  { path: "/", element: <Navigate to="/login" replace /> },
  { path: "/login", element: <LoginPage /> },
  { path: "/citizen", element: <AssistantPage /> },
  { path: "/citizen/bookings", element: <BookingsPage /> },
  { path: "/staff", element: <MyWorkPage /> },
  { path: "/staff/command", element: <CommandBoxPage /> },
  { path: "/staff/workbench", element: <WorkbenchPage /> },
  { path: "/staff/capacity", element: <CapacityPage /> },
  { path: "*", element: <Navigate to="/login" replace /> },
]);
