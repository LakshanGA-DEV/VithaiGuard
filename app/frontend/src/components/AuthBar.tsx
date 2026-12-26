import React, { useEffect, useRef, useState } from "react";
import { vithaiApi } from "../api/client";
import type { UserRole } from "../types/api";
import { Field, codeLabel, errorText } from "./ui";

interface Props {
  role: UserRole;
  csrfToken: string;
  t: (k: string, fb?: string, params?: Record<string, string | number>) => string;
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
  const [expanded, setExpanded] = useState(false);

  // The launcher can open the browser at "/#start=<one-time code>". The part after # never leaves the
  // browser, the code works once, and it is removed from the address bar before it is used.
  const startHandled = useRef(false);
  useEffect(() => {
    if (startHandled.current || !window.location.hash.startsWith("#start=")) return;
    startHandled.current = true;
    const code = window.location.hash.slice("#start=".length);
    window.history.replaceState(null, "", window.location.pathname);
    void exchange(code, true);
  }, []);

  async function handleExchange(e: React.FormEvent) {
    e.preventDefault();
    await exchange(token.trim(), false);
  }

  async function exchange(code: string, openedByLauncher: boolean) {
    setBusy(true);
    try {
      const res = await vithaiApi.exchangeToken(code);
      onAuthChange(res.role, res.csrfToken);
      setToken("");
      if (openedByLauncher && res.credentialsConfigured === false) setShowBootstrap(true);
      onNotify(t("auth.session_established", "Signed in to view."));
    } catch (err) {
      onNotify(errorText(t, err, t("auth.exchange_failed", "Token exchange failed")), true);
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
      onNotify(errorText(t, err, t("auth.bootstrap_failed", "Credential bootstrap failed")), true);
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
      setExpanded(false);
      onNotify(t("auth.role_unlocked", "Unlocked."));
    } catch (err) {
      onNotify(errorText(t, err, t("auth.unlock_failed", "Role unlock failed")), true);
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
      onNotify(errorText(t, err, t("auth.logout_failed", "Logout failed")), true);
    } finally {
      setBusy(false);
    }
  }

  const signedIn = role !== "unauthenticated";
  const unlocked = role === "coordinator" || role === "administrator";

  if (unlocked && !expanded) {
    return (
      <section className="auth-compact" aria-label={t("auth.login_title", "Sign in")}>
        <span>{t("auth.signed_in_as", "Signed in as {role}", { role: codeLabel(t, role) })}</span>
        <button className="btn btn-secondary" type="button" onClick={() => setExpanded(true)}>
          {t("auth.change_role", "Change role")}
        </button>
        <button id="btn-logout" className="btn btn-secondary" type="button" onClick={handleLogout} disabled={busy}>
          {t("auth.logout", "Sign out")}
        </button>
      </section>
    );
  }

  return (
    <section className="card auth-card" aria-label={t("auth.login_title", "Sign in")}>
      <h2>{t("auth.login_title", "Sign in")}</h2>
      {!signedIn && (
        <form onSubmit={handleExchange} className="form-grid">
          <Field
            label={t("auth.step1", "Step 1: one-time start code")}
            hint={t("auth.step1_hint", "Copy the \"Launcher Token\" shown in the window where VithaiGuard was started.")}
          >
            <input id="inp-launcher-token" type="password" value={token} onChange={(e) => setToken(e.target.value)} />
          </Field>
          <button id="btn-exchange" className="btn" type="submit" disabled={busy || !token}>
            {t("auth.exchange_token", "Start")}
          </button>
        </form>
      )}
      <form onSubmit={handleUnlock} className="form-grid">
        <Field label={t("auth.step2", "Step 2: your role")} hint={signedIn ? t("auth.step2_hint", "Needed to record changes. Viewing works without it.") : t("auth.step2_wait", "Available after step 1.")}>
          <select id="sel-role" value={targetRole} onChange={(e) => setTargetRole(e.target.value as "coordinator" | "administrator")}>
            <option value="coordinator">{codeLabel(t, "coordinator")}</option>
            <option value="administrator">{codeLabel(t, "administrator")}</option>
          </select>
        </Field>
        <Field label={t("auth.role_cred_placeholder", "PIN or passphrase for that role")}>
          <input id="inp-role-cred" type="password" value={cred} disabled={!signedIn} onChange={(e) => setCred(e.target.value)} />
        </Field>
        <button id="btn-unlock" className="btn" type="submit" disabled={busy || !signedIn || !cred}>
          {targetRole === "administrator"
            ? t("auth.unlock_admin", "Unlock as administrator")
            : t("auth.unlock_coordinator", "Unlock as coordinator")}
        </button>
      </form>
      <div className="toolbar">
        <button
          id="btn-toggle-bootstrap"
          className="btn btn-secondary"
          type="button"
          onClick={() => setShowBootstrap((s) => !s)}
          disabled={busy || !signedIn}
        >
          {t("auth.bootstrap_toggle", "First time here? Set the PIN and passphrase")}
        </button>
        {signedIn && (
          <button id="btn-logout" className="btn btn-secondary" type="button" onClick={handleLogout} disabled={busy}>
            {t("auth.logout", "Sign out")}
          </button>
        )}
        {unlocked && (
          <button className="btn btn-secondary" type="button" onClick={() => setExpanded(false)}>
            {t("backup.confirm_no", "Cancel")}
          </button>
        )}
      </div>

      {showBootstrap && signedIn && (
        <form id="form-bootstrap-credentials" onSubmit={handleBootstrapCredentials} className="form-grid">
          <Field label={t("auth.bootstrap_coord", "New coordinator PIN")} hint={t("auth.bootstrap_coord_placeholder", "At least 8 characters")}>
            <input id="inp-bootstrap-coord" type="password" minLength={8} value={coordInitCred} onChange={(e) => setCoordInitCred(e.target.value)} required />
          </Field>
          <Field label={t("auth.bootstrap_admin", "New administrator passphrase")} hint={t("auth.bootstrap_admin_placeholder", "At least 12 characters")}>
            <input id="inp-bootstrap-admin" type="password" minLength={12} value={adminInitCred} onChange={(e) => setAdminInitCred(e.target.value)} required />
          </Field>
          <button id="btn-bootstrap-submit" className="btn" type="submit" disabled={busy || coordInitCred.length < 8 || adminInitCred.length < 12}>
            {t("auth.bootstrap_submit", "Save")}
          </button>
        </form>
      )}
    </section>
  );
};
