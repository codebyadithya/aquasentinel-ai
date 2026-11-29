import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Copy, UserPlus } from "lucide-react";
import { Button } from "../../components/ui/button";
import { Dialog } from "../../components/ui/dialog";
import { api, type CreatedUser, type UserRole } from "../../services/api";
import { LoadingBlock, PageHeading, QueryError } from "../app/components";
import { formatDate } from "../app/date-format";

export function UsersPage() {
  const queryClient = useQueryClient();
  const query = useQuery({ queryKey: ["users"], queryFn: api.users });
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [role, setRole] = useState<UserRole>("viewer");
  const [createdUser, setCreatedUser] = useState<CreatedUser | null>(null);
  const create = useMutation({
    mutationFn: () => api.createUser({ email, full_name: fullName, role }),
    onSuccess: async (user) => {
      setCreatedUser(user);
      await queryClient.invalidateQueries({ queryKey: ["users"] });
    },
  });
  const update = useMutation({
    mutationFn: ({
      id,
      values,
    }: {
      id: string;
      values: { role?: UserRole; is_active?: boolean };
    }) => api.updateUser(id, values),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["users"] }),
  });
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    create.mutate();
  }
  if (query.isPending) return <LoadingBlock label="Loading workspace users" />;
  if (query.isError)
    return (
      <QueryError
        message={query.error.message}
        onRetry={() => void query.refetch()}
      />
    );

  return (
    <div className="app-page">
      <PageHeading
        eyebrow="Workspace access"
        title="User management"
        description="Provision named accounts and assign workspace roles. This MVP uses one workspace and does not provide organization-level tenancy."
      />
      {create.isError && (
        <p className="form-error" role="alert">
          {create.error.message}
        </p>
      )}
      {createdUser && (
        <Dialog
          description="The temporary password is shown once. Share it through your approved private channel; the user must change it on first sign-in."
          title="User created · temporary password"
          trigger={
            <Button icon={<Copy size={15} />} variant="secondary">
              View one-time password for {createdUser.email}
            </Button>
          }
        >
          <div className="secret-panel">
            <p className="secret-warning">
              This password cannot be retrieved after you close this dialog.
            </p>
            <label className="form-label" htmlFor="one-time-password">
              Temporary password
            </label>
            <input
              className="input"
              id="one-time-password"
              readOnly
              type="text"
              value={createdUser.temporary_password}
              onFocus={(event) => event.target.select()}
            />
            <div className="dialog-actions">
              <Button
                onClick={() =>
                  void navigator.clipboard.writeText(
                    createdUser.temporary_password,
                  )
                }
                variant="secondary"
              >
                Copy password
              </Button>
              <Button onClick={() => setCreatedUser(null)}>
                I have saved it
              </Button>
            </div>
          </div>
        </Dialog>
      )}
      <section className="app-panel user-list-panel">
        <div className="panel-heading">
          <div>
            <p className="eyebrow">Authorized accounts</p>
            <h2>Workspace users</h2>
          </div>
          <span className="panel-count">{query.data.length} users</span>
        </div>
        <div className="table-scroll">
          <table className="app-table">
            <thead>
              <tr>
                <th>User</th>
                <th>Role</th>
                <th>Status</th>
                <th>Last sign-in</th>
                <th>Access</th>
              </tr>
            </thead>
            <tbody>
              {query.data.map((user) => (
                <tr key={user.id}>
                  <td>
                    <strong>{user.full_name}</strong>
                    <small className="table-subline">{user.email}</small>
                  </td>
                  <td>
                    <select
                      aria-label={`Role for ${user.email}`}
                      className="station-select"
                      onChange={(event) =>
                        update.mutate({
                          id: user.id,
                          values: { role: event.target.value as UserRole },
                        })
                      }
                      value={user.role}
                    >
                      <option value="admin">Administrator</option>
                      <option value="operator">Operator</option>
                      <option value="viewer">Viewer</option>
                    </select>
                  </td>
                  <td>
                    <span
                      className={`user-state ${user.is_active ? "user-state--active" : "user-state--inactive"}`}
                    >
                      {user.is_active ? "Active" : "Disabled"}
                    </span>
                    {user.must_change_password && (
                      <small className="table-subline">
                        Must change password
                      </small>
                    )}
                  </td>
                  <td>{formatDate(user.last_login_at)}</td>
                  <td>
                    <Button
                      disabled={update.isPending}
                      onClick={() =>
                        update.mutate({
                          id: user.id,
                          values: { is_active: !user.is_active },
                        })
                      }
                      variant="quiet"
                    >
                      {user.is_active ? "Disable" : "Reactivate"}
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {update.isError && (
          <p className="form-error" role="alert">
            {update.error.message}
          </p>
        )}
        <p className="data-integrity-note">
          Disabling a user revokes their active sessions. Role changes also
          require a fresh sign-in.
        </p>
      </section>
      <section className="app-panel provision-panel">
        <div className="panel-heading">
          <div>
            <p className="eyebrow">Administrator action</p>
            <h2>Invite a workspace user</h2>
          </div>
        </div>
        <form className="user-create-form" onSubmit={submit}>
          <div>
            <label className="form-label" htmlFor="user-full-name">
              Full name
            </label>
            <input
              className="input"
              id="user-full-name"
              onChange={(event) => setFullName(event.target.value)}
              required
              value={fullName}
            />
          </div>
          <div>
            <label className="form-label" htmlFor="user-email">
              Email
            </label>
            <input
              autoComplete="email"
              className="input"
              id="user-email"
              onChange={(event) => setEmail(event.target.value)}
              required
              type="email"
              value={email}
            />
          </div>
          <div>
            <label className="form-label" htmlFor="user-role">
              Role
            </label>
            <select
              className="input"
              id="user-role"
              onChange={(event) => setRole(event.target.value as UserRole)}
              value={role}
            >
              <option value="viewer">Viewer · read-only</option>
              <option value="operator">
                Operator · read and operational access
              </option>
              <option value="admin">
                Administrator · full workspace administration
              </option>
            </select>
          </div>
          <Button
            disabled={create.isPending}
            icon={<UserPlus size={16} />}
            type="submit"
          >
            {create.isPending ? "Creating…" : "Create user"}
          </Button>
        </form>
        <p className="data-integrity-note">
          A cryptographically random temporary password is returned once. No
          password is sent by email automatically.
        </p>
      </section>
    </div>
  );
}
