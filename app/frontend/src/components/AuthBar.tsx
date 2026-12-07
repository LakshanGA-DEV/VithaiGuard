import React, { useState } from "react";
import { vithaiApi } from "../api/client";
import type { UserRole } from "../types/api";

interface Props {
  role: UserRole;
  csrfToken: string;
  t: (k: string, fb?: string) => string;
  onAuthChange: (role: UserRole, csrf: string) => void;
  onNotify: (msg: string, isError?: boolean) => void;
}

export const AuthBar: React.FC<Props> = ({ role, csrfToken, t, onAuthChange, onNotify }) => {
  const [token, setToken] = useState("");
  const [cred, setCred] = useState("");
  const [targetRole, setTargetRole] = useState<"coordinator" | "administrator">("coordinator");
  const [showBootstrap, setShowBootstrap] = useState(false);
  const [coordInitCred, setCoordInitCred] = useState("");
  const [adminInitCred, setAdminInitCred] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleExchange(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await vithaiApi.exchangeToken(token.trim());
      onAuthChange(res.role, res.csrfToken);
      setToken("");
      onNotify(t("auth.session_established", `Session established (${res.role}).`));
    } catch (err) {
      onNotify(err instanceof Error ? err.message : t("auth.exchange_failed", "Token exchange failed"), true);
    } finally {
      setBusy(false);
    }
  }

  async function handleBootstrapCredentials(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await vithaiApi.bootstrapCredentials(csrfToken, {
        coordinatorCredential: coordInitCred,
        adminCredential: adminInitCred,
      });
      setCoordInitCred("");
      setAdminInitCred("");
      setShowBootstrap(false);
      onNotify(t("auth.bootstrap_complete", "Initial coordinator and administrator credentials configured."));
    } catch (err) {
      onNotify(err instanceof Error ? err.message : t("auth.bootstrap_failed", "Credential bootstrap failed"), true);
    } finally {
      setBusy(false);
    }
  }

  async function handleUnlock(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await vithaiApi.unlockRole(csrfToken, targetRole, cred);
      onAuthChange(res.role, res.csrfToken ?? csrfToken);
      setCred("");
      onNotify(t("auth.role_unlocked", `Unlocked ${res.role} role.`));
    } catch (err) {
      onNotify(err instanceof Error ? err.message : t("auth.unlock_failed", "Role unlock failed"), true);
    } finally {
      setBusy(false);
    }
  }

  async function handleLogout() {
    setBusy(true);
    try {
      await vithaiApi.logout(csrfToken);
      onAuthChange("unauthenticated", "");
      onNotify(t("auth.logged_out", "Local session closed."));
    } catch (err) {
      onNotify(err instanceof Error ? err.message : t("auth.logout_failed", "Logout failed"), true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card" aria-label={t("auth.login_title", "Localhost Session Bootstrap")}>
      <div className="toolbar">
        <form onSubmit={handleExchange} className="toolbar" style={{ marginBottom: 0 }}>
          <input
            id="inp-launcher-token"
            type="password"
            value={token}
            onChange={(e) => setToken(e.target.value)}
            placeholder={t("auth.launcher_token_placeholder", "Single-use launcherToken")}
            aria-label={t("auth.launcher_token", "Launcher Token")}
            style={{ width: 220 }}
          />
          <button id="btn-exchange" className="btn" type="submit" disabled={busy || !token}>
            {t("auth.exchange_token", "Exchange Token")}
          </button>
        </form>
        <form onSubmit={handleUnlock} className="toolbar" style={{ marginBottom: 0 }}>
          <input
            id="inp-role-cred"
            type="password"
            value={cred}
            onChange={(e) => setCred(e.target.value)}
            placeholder={t("auth.role_cred_placeholder", "Coordinator PIN / Admin Passphrase")}
            aria-label={t("auth.role_cred", "Role Credential")}
            style={{ width: 220 }}
          />
          <select
            id="sel-role"
            value={targetRole}
            onChange={(e) => setTargetRole(e.target.value as "coordinator" | "administrator")}
            aria-label={t("auth.target_role", "Target Role")}
            style={{ width: 150 }}
          >
            <option value="coordinator">{t("role.coordinator", "coordinator")}</option>
            <option value="administrator">{t("role.administrator", "administrator")}</option>
          </select>
          <button id="btn-unlock" className="btn btn-secondary" type="submit" disabled={busy || role === "unauthenticated" || !cred}>
            {targetRole === "administrator"
              ? t("auth.unlock_admin", "Unlock Administrator Role")
              : t("auth.unlock_coordinator", "Unlock Coordinator Role")}
          </button>
        </form>
        <button
          id="btn-toggle-bootstrap"
          className="btn btn-secondary"
          type="button"
          onClick={() => setShowBootstrap((s) => !s)}
          disabled={busy || role === "unauthenticated"}
        >
          {t("auth.bootstrap_toggle", "Initial Setup (Bootstrap Credentials)")}
        </button>
        {role !== "unauthenticated" && (
          <button id="btn-logout" className="btn btn-secondary" type="button" onClick={handleLogout} disabled={busy}>
            {t("auth.logout", "Logout")}
          </button>
        )}
      </div>

      {showBootstrap && role !== "unauthenticated" && (
        <form id="form-bootstrap-credentials" onSubmit={handleBootstrapCredentials} className="form-grid" style={{ marginTop: 12 }}>
          <input
            id="inp-bootstrap-coord"
            type="password"
            minLength={8}
            value={coordInitCred}
            onChange={(e) => setCoordInitCred(e.target.value)}
            placeholder={t("auth.bootstrap_coord_placeholder", "New Coordinator Credential (min 8 chars)")}
            aria-label={t("auth.bootstrap_coord", "Initial Coordinator Credential")}
            required
          />
          <input
            id="inp-bootstrap-admin"
            type="password"
            minLength={12}
            value={adminInitCred}
            onChange={(e) => setAdminInitCred(e.target.value)}
            placeholder={t("auth.bootstrap_admin_placeholder", "New Admin Passphrase (min 12 chars)")}
            aria-label={t("auth.bootstrap_admin", "Initial Administrator Passphrase")}
            required
          />
          <button id="btn-bootstrap-submit" className="btn" type="submit" disabled={busy || coordInitCred.length < 8 || adminInitCred.length < 12}>
            {t("auth.bootstrap_submit", "Save Initial Credentials")}
          </button>
        </form>
      )}
    </section>
  );
};
