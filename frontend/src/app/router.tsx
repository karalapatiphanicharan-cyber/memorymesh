import { lazy, Suspense, type ComponentType } from "react";
import { createBrowserRouter, Navigate } from "react-router-dom";
import { AppLayout } from "../components/layout/AppLayout";
import { LoadingState } from "../components/common/LoadingState";

const DashboardPage = lazy(() =>
  import("../pages/DashboardPage").then((module) => ({ default: module.DashboardPage })),
);
const ChatPage = lazy(() =>
  import("../pages/ChatPage").then((module) => ({ default: module.ChatPage })),
);
const MemoriesPage = lazy(() =>
  import("../pages/MemoriesPage").then((module) => ({ default: module.MemoriesPage })),
);
const GraphPage = lazy(() =>
  import("../pages/GraphPage").then((module) => ({ default: module.GraphPage })),
);
const TimelinePage = lazy(() =>
  import("../pages/TimelinePage").then((module) => ({ default: module.TimelinePage })),
);
const ConflictsPage = lazy(() =>
  import("../pages/ConflictsPage").then((module) => ({ default: module.ConflictsPage })),
);
const SettingsPage = lazy(() =>
  import("../pages/SettingsPage").then((module) => ({ default: module.SettingsPage })),
);
const NotFoundPage = lazy(() =>
  import("../pages/NotFoundPage").then((module) => ({ default: module.NotFoundPage })),
);

function page(Component: ComponentType) {
  return (
    <Suspense
      fallback={
        <div className="px-4 py-10 sm:px-6">
          <LoadingState variant="rows" rows={6} label="Loading view…" />
        </div>
      }
    >
      <Component />
    </Suspense>
  );
}

export const router = createBrowserRouter([
  {
    path: "/",
    element: <AppLayout />,
    children: [
      { index: true, element: <Navigate to="/dashboard" replace /> },
      { path: "dashboard", element: page(DashboardPage) },
      { path: "chat", element: page(ChatPage) },
      { path: "memories", element: page(MemoriesPage) },
      { path: "graph", element: page(GraphPage) },
      { path: "timeline", element: page(TimelinePage) },
      { path: "conflicts", element: page(ConflictsPage) },
      { path: "settings", element: page(SettingsPage) },
      { path: "*", element: page(NotFoundPage) },
    ],
  },
]);
