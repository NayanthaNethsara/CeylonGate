import { createBrowserRouter, Navigate } from "react-router";
import { AppLayout } from "@/app/layout";
import { AccessPage } from "@/views/access-page";
import { BookPage } from "@/views/book-page";
import { FeedPage } from "@/views/feed-page";
import { RidePage } from "@/views/ride-page";
import { RidesPage } from "@/views/rides-page";

export const router = createBrowserRouter([
  {
    element: <AppLayout />,
    children: [
      { path: "/", element: <BookPage /> },
      { path: "/rides", element: <RidesPage /> },
      { path: "/rides/:rideId", element: <RidePage /> },
      { path: "/feed", element: <FeedPage /> },
      { path: "/access", element: <AccessPage /> },
    ],
  },
  { path: "*", element: <Navigate to="/" replace /> },
]);
