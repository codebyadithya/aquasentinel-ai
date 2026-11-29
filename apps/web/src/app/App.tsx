import { lazy, Suspense } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { motion, MotionConfig } from "motion/react";
import {
  BrowserRouter,
  Navigate,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";
import { AppLayout } from "../features/app/app-layout";
import {
  AuthProvider,
  ChangePasswordPage,
  LoginPage,
  ProtectedRoute,
} from "../features/auth/auth";
import { DeviceDetailPage } from "../features/devices/device-detail-page";
import { DevicesPage } from "../features/devices/devices-page";
import { DashboardPage } from "../features/dashboard/dashboard-page";
import { MonitorPage } from "../features/monitor/monitor-page";
import { UsersPage } from "../features/users/users-page";
import { DesignSystemPage } from "../pages/design-system-page";
import { HomePage } from "../pages/home-page";

const GeospatialMapPage = lazy(() =>
  import("../features/map/geospatial-map-page").then((module) => ({
    default: module.GeospatialMapPage,
  })),
);
const SatelliteDataPage = lazy(() =>
  import("../features/satellite/satellite-data-page").then((module) => ({
    default: module.SatelliteDataPage,
  })),
);
const AnalysisPage = lazy(() =>
  import("../features/analysis/analysis-page").then((module) => ({
    default: module.AnalysisPage,
  })),
);
const IntelligencePage = lazy(() =>
  import("../features/environmental-intelligence/intelligence-page").then(
    (module) => ({ default: module.IntelligencePage }),
  ),
);

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: (count, error) =>
        !("status" in error && error.status === 401) && count < 1,
      refetchOnWindowFocus: true,
    },
    mutations: { retry: false },
  },
});

function ApplicationRoutes() {
  const location = useLocation();
  return (
    <motion.div
      key={location.pathname}
      animate={{ opacity: 1, y: 0 }}
      initial={{ opacity: 0, y: 5 }}
      transition={{ duration: 0.22, ease: [0.2, 0.7, 0.2, 1] }}
    >
      <Routes location={location}>
        <Route element={<HomePage />} path="/" />
        <Route element={<LoginPage />} path="/login" />
        <Route element={<ProtectedRoute />}>
          <Route element={<AppLayout />} path="/app">
            <Route element={<DashboardPage />} index />
            <Route element={<MonitorPage />} path="monitor" />
            <Route
              element={
                <Suspense
                  fallback={
                    <div className="map-loading">
                      Loading geospatial workspace…
                    </div>
                  }
                >
                  <GeospatialMapPage />
                </Suspense>
              }
              path="map"
            />
            <Route
              element={
                <Suspense
                  fallback={
                    <div className="map-loading">
                      Loading satellite catalogue workspace…
                    </div>
                  }
                >
                  <SatelliteDataPage />
                </Suspense>
              }
              path="satellite-data"
            />
            <Route
              element={
                <Suspense
                  fallback={
                    <div className="map-loading">
                      Loading environmental analysis workspace…
                    </div>
                  }
                >
                  <AnalysisPage />
                </Suspense>
              }
              path="analysis"
            />
            <Route
              element={
                <Suspense
                  fallback={
                    <div className="map-loading">
                      Loading environmental intelligence…
                    </div>
                  }
                >
                  <IntelligencePage />
                </Suspense>
              }
              path="assessments"
            />
            <Route
              element={
                <Suspense
                  fallback={
                    <div className="map-loading">
                      Loading assessment record…
                    </div>
                  }
                >
                  <IntelligencePage />
                </Suspense>
              }
              path="assessments/:id"
            />
            <Route
              element={
                <Suspense
                  fallback={
                    <div className="map-loading">Loading sampling planner…</div>
                  }
                >
                  <IntelligencePage />
                </Suspense>
              }
              path="sampling-plan"
            />
            <Route
              element={
                <Suspense
                  fallback={
                    <div className="map-loading">Loading field data…</div>
                  }
                >
                  <IntelligencePage />
                </Suspense>
              }
              path="field-data"
            />
            <Route element={<DevicesPage />} path="devices" />
            <Route element={<DeviceDetailPage />} path="devices/:id" />
            <Route element={<ChangePasswordPage />} path="change-password" />
            <Route element={<ProtectedRoute adminOnly />}>
              <Route element={<UsersPage />} path="users" />
            </Route>
          </Route>
        </Route>
        {import.meta.env.DEV && (
          <Route element={<DesignSystemPage />} path="/__design-system" />
        )}
        <Route element={<Navigate replace to="/" />} path="*" />
      </Routes>
    </motion.div>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AuthProvider>
          <MotionConfig reducedMotion="user">
            <ApplicationRoutes />
          </MotionConfig>
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
