import {
  Activity,
  FlaskConical,
  FileSpreadsheet,
  ChevronDown,
  Compass,
  Map,
  LayoutDashboard,
  Layers3,
  LogOut,
  Menu,
  Radio,
  Satellite,
  Users,
  X,
} from "lucide-react";
import { useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "../auth/context";
import { api } from "../../services/api";
import { IconButton } from "../../components/ui/button";

const navigation = [
  { to: "/app", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/app/monitor", label: "Live monitoring", icon: Activity },
  { to: "/app/devices", label: "Devices", icon: Radio },
  { to: "/app/map", label: "Geospatial map", icon: Map },
  { to: "/app/satellite-data", label: "Satellite Data", icon: Satellite },
  { to: "/app/analysis", label: "Environmental layers", icon: Layers3 },
  {
    to: "/app/assessments",
    label: "Environmental intelligence",
    icon: FlaskConical,
  },
  { to: "/app/sampling-plan", label: "Sampling planner", icon: Map },
  { to: "/app/field-data", label: "Field data", icon: FileSpreadsheet },
];

function titleFor(path: string) {
  if (path.includes("sampling-plan")) return "Sampling planner";
  if (path.includes("field-data")) return "Field data";
  if (path.includes("assessments")) return "Environmental intelligence";
  if (path.includes("change-password")) return "Account security";
  if (path.includes("/users")) return "User management";
  if (path.includes("/devices/")) return "Device detail";
  if (path.includes("/devices")) return "Devices";
  if (path.includes("/monitor")) return "Live monitoring";
  if (path.includes("/map")) return "Geospatial map";
  if (path.includes("/satellite-data")) return "Satellite Data Explorer";
  if (path.includes("/analysis")) return "Environmental analysis";
  return "Operations overview";
}

export function AppLayout() {
  const { user } = useAuth();
  const location = useLocation();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);
  const service = useQuery({
    queryKey: ["dashboard", 24],
    queryFn: () => api.dashboard(24),
    staleTime: 30_000,
  });
  const logout = useMutation({
    mutationFn: api.logout,
    onSettled: () => {
      queryClient.clear();
      navigate("/login", { replace: true });
    },
  });

  return (
    <div className="application-shell">
      <aside className={`app-sidebar ${mobileOpen ? "app-sidebar--open" : ""}`}>
        <NavLink
          aria-label="AquaSentinel AI overview"
          className="app-sidebar__brand"
          onClick={() => setMobileOpen(false)}
          to="/app"
        >
          <img alt="AquaSentinel AI" src="/branding/logo-wordmark.png" />
        </NavLink>
        <div className="app-sidebar__workspace">
          <span className="app-sidebar__workspace-mark">
            <Compass size={16} />
          </span>
          <span>
            <strong>Coastal freshwater</strong>
            <small>Monitoring workspace</small>
          </span>
          <ChevronDown aria-hidden="true" size={15} />
        </div>
        <p className="app-nav-label">Operations</p>
        <nav aria-label="Application navigation" className="app-nav">
          {navigation.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              end={end}
              key={to}
              onClick={() => setMobileOpen(false)}
              to={to}
            >
              <Icon aria-hidden="true" size={17} strokeWidth={1.8} />
              {label}
              {to.endsWith("monitor") && (
                <span
                  className="app-nav__live"
                  aria-label="Live telemetry available"
                />
              )}
            </NavLink>
          ))}
          {user?.role === "admin" && (
            <NavLink onClick={() => setMobileOpen(false)} to="/app/users">
              <Users aria-hidden="true" size={17} />
              User management
            </NavLink>
          )}
        </nav>
        <div className="app-sidebar__bottom">
          <div className="workspace-note">
            <span className="workspace-note__line" />
            <div>
              <strong>Evidence first</strong>
              <small>Measurements retain source and quality context.</small>
            </div>
          </div>
          <div className="sidebar-user">
            <span className="sidebar-user__avatar" aria-hidden="true">
              {user?.full_name
                .split(/\s+/)
                .map((part) => part[0])
                .slice(0, 2)
                .join("")
                .toUpperCase()}
            </span>
            <span className="sidebar-user__details">
              <strong>{user?.full_name}</strong>
              <small>{user?.role}</small>
            </span>
            <button
              aria-label="Sign out"
              className="sidebar-user__logout"
              disabled={logout.isPending}
              onClick={() => logout.mutate()}
              title="Sign out"
              type="button"
            >
              <LogOut size={16} />
            </button>
          </div>
        </div>
      </aside>
      {mobileOpen && (
        <button
          aria-label="Close navigation overlay"
          className="app-scrim"
          onClick={() => setMobileOpen(false)}
          type="button"
        />
      )}
      <div className="app-main-column">
        <header className="app-topbar">
          <IconButton
            className="app-mobile-menu"
            label={mobileOpen ? "Close navigation" : "Open navigation"}
            onClick={() => setMobileOpen((open) => !open)}
          >
            {mobileOpen ? <X size={18} /> : <Menu size={18} />}
          </IconButton>
          <div className="app-topbar__title">
            <span>Workspace /</span>
            <strong>{titleFor(location.pathname)}</strong>
          </div>
          <div
            className={`service-indicator ${service.isError ? "service-indicator--down" : ""}`}
            role="status"
          >
            <span aria-hidden="true" />
            {service.isError
              ? "API unavailable"
              : service.isPending
                ? "Connecting"
                : "API connected"}
          </div>
          <button
            className="topbar-user"
            onClick={() => logout.mutate()}
            title="Sign out"
            type="button"
          >
            <span className="topbar-user__avatar">
              {user?.full_name.slice(0, 1).toUpperCase()}
            </span>
            <span>{user?.full_name.split(" ")[0]}</span>
            <LogOut aria-hidden="true" size={15} />
          </button>
        </header>
        <main className="app-content">
          <Outlet />
        </main>
        <footer className="app-footer">
          <span>AquaSentinel AI · Coastal Freshwater Monitoring</span>
          <span>
            Observations retain their source classification and limitations.
          </span>
        </footer>
      </div>
    </div>
  );
}
