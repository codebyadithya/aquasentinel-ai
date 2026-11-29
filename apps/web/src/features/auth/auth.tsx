import {
  useEffect,
  useMemo,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import { Navigate, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { LockKeyhole, LogIn } from "lucide-react";
import { api, ApiError } from "../../services/api";
import { Button } from "../../components/ui/button";
import { EmptyState } from "../../components/ui/feedback";
import { AuthContext, useAuth } from "./context";

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  useEffect(() => {
    const expire = () => {
      void queryClient.setQueryData(["auth", "me"], null);
    };
    window.addEventListener("aquasentinel:session-expired", expire);
    return () =>
      window.removeEventListener("aquasentinel:session-expired", expire);
  }, [queryClient]);
  const query = useQuery({
    queryKey: ["auth", "me"],
    queryFn: async () => {
      try {
        return await api.me();
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null;
        throw error;
      }
    },
    retry: false,
    staleTime: 30_000,
  });
  const value = useMemo(() => ({ user: query.data ?? null }), [query.data]);
  if (query.isPending)
    return (
      <div className="app-boot" role="status">
        Checking secure session…
      </div>
    );
  if (query.isError)
    return <ServiceUnavailable onRetry={() => void query.refetch()} />;
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function ProtectedRoute({ adminOnly = false }: { adminOnly?: boolean }) {
  const { user } = useAuth();
  const location = useLocation();
  if (!user)
    return <Navigate replace state={{ from: location.pathname }} to="/login" />;
  if (
    user.must_change_password &&
    location.pathname !== "/app/change-password"
  ) {
    return <Navigate replace to="/app/change-password" />;
  }
  if (adminOnly && user.role !== "admin") return <Navigate replace to="/app" />;
  return <Outlet />;
}

export function ServiceUnavailable({ onRetry }: { onRetry: () => void }) {
  return (
    <main className="auth-page">
      <section className="auth-card" aria-label="Service connection status">
        <img
          className="auth-wordmark"
          src="/branding/logo-wordmark.png"
          alt="AquaSentinel AI"
        />
        <EmptyState
          description="The API or database is not responding. Check that the backend is running and ready, then retry."
          icon={<LockKeyhole size={21} />}
          title="Application service unavailable"
        />
        <Button onClick={onRetry} variant="secondary">
          Retry connection
        </Button>
      </section>
    </main>
  );
}

export function LoginPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const mutation = useMutation({
    mutationFn: () => api.login(email, password),
    onSuccess: (result) => {
      queryClient.setQueryData(["auth", "me"], result.user);
      const destination = result.must_change_password
        ? "/app/change-password"
        : ((location.state as { from?: string } | null)?.from ?? "/app");
      navigate(destination, { replace: true });
    },
  });
  if (user)
    return (
      <Navigate
        replace
        to={user.must_change_password ? "/app/change-password" : "/app"}
      />
    );

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    mutation.mutate();
  }

  return (
    <main className="auth-page">
      <section className="auth-card" aria-labelledby="login-title">
        <a className="auth-home" href="/" aria-label="AquaSentinel AI home">
          <img
            className="auth-wordmark"
            src="/branding/logo-wordmark.png"
            alt="AquaSentinel AI"
          />
        </a>
        <p className="eyebrow">Secure workspace</p>
        <h1 id="login-title">Sign in to AquaSentinel</h1>
        <p className="auth-intro">
          Access monitoring operations and device telemetry for your workspace.
        </p>
        <form className="auth-form" onSubmit={submit}>
          <label className="form-label" htmlFor="login-email">
            Email address
          </label>
          <input
            autoComplete="username"
            className="input"
            id="login-email"
            onChange={(e) => setEmail(e.target.value)}
            required
            type="email"
            value={email}
          />
          <label className="form-label" htmlFor="login-password">
            Password
          </label>
          <input
            autoComplete="current-password"
            className="input"
            id="login-password"
            onChange={(e) => setPassword(e.target.value)}
            required
            type="password"
            value={password}
          />
          {mutation.isError && (
            <p className="form-error" role="alert">
              {mutation.error instanceof ApiError &&
              mutation.error.status === 401
                ? "Email or password is incorrect."
                : mutation.error.message}
            </p>
          )}
          <Button
            disabled={mutation.isPending}
            icon={<LogIn aria-hidden="true" size={16} />}
            type="submit"
          >
            {mutation.isPending ? "Signing in…" : "Sign in"}
          </Button>
        </form>
        <p className="auth-footnote">
          Accounts are provisioned by an administrator. Public sign-up is
          disabled.
        </p>
      </section>
    </main>
  );
}

export function ChangePasswordPage() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const mutation = useMutation({
    mutationFn: () => api.changePassword(currentPassword, newPassword),
    onSuccess: (result) => {
      queryClient.setQueryData(["auth", "me"], result.user);
      navigate("/app", { replace: true });
    },
  });
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (newPassword !== confirmation) return;
    mutation.mutate();
  }
  return (
    <main className="auth-page">
      <section className="auth-card" aria-labelledby="password-title">
        <img
          className="auth-wordmark"
          src="/branding/logo-wordmark.png"
          alt="AquaSentinel AI"
        />
        <p className="eyebrow">Account security</p>
        <h1 id="password-title">Choose a new password</h1>
        <p className="auth-intro">
          Your administrator issued a temporary password. Change it before
          continuing.
        </p>
        <form className="auth-form" onSubmit={submit}>
          <label className="form-label" htmlFor="current-password">
            Temporary password
          </label>
          <input
            autoComplete="current-password"
            className="input"
            id="current-password"
            onChange={(e) => setCurrentPassword(e.target.value)}
            required
            type="password"
            value={currentPassword}
          />
          <label className="form-label" htmlFor="new-password">
            New password
          </label>
          <input
            autoComplete="new-password"
            className="input"
            id="new-password"
            minLength={12}
            onChange={(e) => setNewPassword(e.target.value)}
            required
            type="password"
            value={newPassword}
          />
          <label className="form-label" htmlFor="confirm-password">
            Confirm new password
          </label>
          <input
            autoComplete="new-password"
            className="input"
            id="confirm-password"
            minLength={12}
            onChange={(e) => setConfirmation(e.target.value)}
            required
            type="password"
            value={confirmation}
          />
          {confirmation && newPassword !== confirmation && (
            <p className="form-error" role="alert">
              Passwords do not match.
            </p>
          )}
          {mutation.isError && (
            <p className="form-error" role="alert">
              {mutation.error.message}
            </p>
          )}
          <Button
            disabled={mutation.isPending || newPassword !== confirmation}
            type="submit"
          >
            Update password
          </Button>
        </form>
      </section>
    </main>
  );
}
