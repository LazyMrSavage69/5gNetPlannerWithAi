import { Navigate, createBrowserRouter } from "react-router-dom";

import App from "./App";
import { Topbar } from "./components/Layout/Topbar";
import { DashboardPage } from "./pages/DashboardPage";
import { LoginPage } from "./pages/LoginPage";
import { MapPage } from "./pages/MapPage";
import { RegisterPage } from "./pages/RegisterPage";
import { ScenarioComparisonPage } from "./pages/ScenarioComparisonPage";
import { useAuthStore } from "./store/authStore";

function ProtectedRoute({ children }: { children: JSX.Element }) {
  const token = useAuthStore((state) => state.accessToken);
  if (!token) {
    return <Navigate to="/login" replace />;
  }
  return children;
}

function AppShell({ children }: { children: JSX.Element }) {
  return (
    <div className="h-full w-full">
      <Topbar />
      <div className="h-[calc(100%-64px)]">{children}</div>
    </div>
  );
}

export const router = createBrowserRouter([
  {
    path: "/",
    element: <App />,
    children: [
      { index: true, element: <Navigate to="/dashboard" replace /> },
      { path: "login", element: <LoginPage /> },
      { path: "register", element: <RegisterPage /> },
      {
        path: "dashboard",
        element: (
          <ProtectedRoute>
            <AppShell>
              <DashboardPage />
            </AppShell>
          </ProtectedRoute>
        ),
      },
      {
        path: "projects/:projectId/map",
        element: (
          <ProtectedRoute>
            <AppShell>
              <MapPage />
            </AppShell>
          </ProtectedRoute>
        ),
      },
      {
        path: "projects/:projectId/scenarios",
        element: (
          <ProtectedRoute>
            <AppShell>
              <ScenarioComparisonPage />
            </AppShell>
          </ProtectedRoute>
        ),
      },
    ],
  },
]);
