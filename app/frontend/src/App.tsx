import React, { useCallback, useEffect, useRef, useState } from "react";
import { vithaiApi } from "./api/client";
import { AuthBar } from "./components/AuthBar";
import { DashboardWorkspace } from "./components/DashboardWorkspace";
import { DistributionWorkspace } from "./components/DistributionWorkspace";
import { InventoryWorkspace } from "./components/InventoryWorkspace";
import { PlanningWorkspace } from "./components/PlanningWorkspace";
import { ReportsSystemWorkspace, type BackupIdentityState } from "./components/ReportsSystemWorkspace";
import { useLocale } from "./i18n/useLocale";
import type { OperationalSnapshot, UserRole } from "./types/api";

type TabId = "dashboard" | "inventory" | "distribution" | "planning" | "reports";
const TABS: Array<{ id: TabId; i18nKey: string; fallback: string }> = [
  { id: "dashboard", i18nKey: "nav.dashboard", fallback: "Dashboard" },
  { id: "inventory", i18nKey: "nav.inventory", fallback: "Inventory & Quality" },
  { id: "distribution", i18nKey: "nav.distribution", fallback: "Distribution & Loans" },
  { id: "planning", i18nKey: "nav.planning", fallback: "Planning & Conservation" },
  { id: "reports", i18nKey: "nav.reports", fallback: "Reports & System" },
];

export default function App() {
  const { lang, t, toggleLang } = useLocale();
  const [role, setRole] = useState<UserRole>("unauthenticated");
  const [csrfToken, setCsrfToken] = useState("");
  const [activeTab, setActiveTab] = useState<TabId>("dashboard");
  const [demoProfile, setDemoProfile] = useState<string>("default");
  const [workspaceEpoch, setWorkspaceEpoch] = useState<string>("ep0");
  const [actorId, setActorId] = useState<string>("anon");
  const [verifiedAdjustmentScope, setVerifiedAdjustmentScope] = useState<{
    bankId: string; role: string; actorId: string; demoProfile: string; workspaceEpoch: string;
  } | null>(null);
  const refreshSequence = useRef(0);
  const [snapshot, setSnapshot] = useState<OperationalSnapshot | null>(null);
  const [statusMsg, setStatusMsg] = useState("");
  const [statusIsErr, setStatusIsErr] = useState(false);
  const [backupIdentity, setBackupIdentity] = useState<BackupIdentityState>({
    backupPath: "",
    expectedSha256: "",
    expectedLogicalHash: "",
  });
  const tabRefs = useRef<Array<HTMLButtonElement | null>>([]);

  const notify = useCallback((msg: string, isErr = false) => {
    setStatusMsg(msg);
    setStatusIsErr(isErr);
  }, []);

  const refreshSnapshot = useCallback(async () => {
    const seq = ++refreshSequence.current;
    setVerifiedAdjustmentScope(null);
    const [snap, health] = await Promise.all([vithaiApi.getSnapshot(), vithaiApi.getHealth()]);
    // Older async refreshes cannot overwrite a newer authentication/workspace binding.
    if (seq !== refreshSequence.current) return;
    if (health.authenticated !== true || typeof health.sessionRole !== "string" ||
        typeof health.actorId !== "string" || typeof health.demoProfile !== "string" ||
        typeof health.workspaceEpoch !== "string" || health.workspaceEpoch === "ep0" ||
        health.seedBankId !== snap.bank.seed_bank_id) {
      throw new Error("Unable to verify current authenticated workspace identity.");
    }
    setSnapshot(snap);
    setDemoProfile(health.demoProfile);
    setWorkspaceEpoch(health.workspaceEpoch);
    setActorId(health.actorId);
    setVerifiedAdjustmentScope({
      bankId: snap.bank.seed_bank_id, role: health.sessionRole, actorId: health.actorId,
      demoProfile: health.demoProfile, workspaceEpoch: health.workspaceEpoch,
    });
  }, []);

  const handleAuthChange = useCallback(
    (newRole: UserRole, newCsrf: string) => {
      ++refreshSequence.current;
      setVerifiedAdjustmentScope(null);
      setRole(newRole);
      setCsrfToken(newCsrf);
      if (newRole !== "unauthenticated") {
        refreshSnapshot().catch((e) => notify(e instanceof Error ? e.message : "Snapshot failed", true));
      } else {
        setSnapshot(null);
      }
    },
    [notify, refreshSnapshot]
  );

  // Secure same-origin session resumption & workspace identity binding on initial mount / browser reload
  // Zero credentials or CSRF secrets persisted in Web Storage; uses HttpOnly SameSite=Strict session cookie.
  useEffect(() => {
    let active = true;
    vithaiApi
      .getHealth()
      .then((h: Record<string, unknown>) => {
        if (!active) return;
        if (typeof h.demoProfile === "string") setDemoProfile(h.demoProfile);
        if (typeof h.workspaceEpoch === "string") setWorkspaceEpoch(h.workspaceEpoch);
        if (typeof h.actorId === "string") setActorId(h.actorId);
        if (h.authenticated === true && typeof h.sessionRole === "string" && typeof h.csrfToken === "string") {
          handleAuthChange(h.sessionRole as UserRole, h.csrfToken);
        }
      })
      .catch(() => {
        // Unauthenticated or unreachable loopback server
      });
    return () => {
      active = false;
    };
  }, [handleAuthChange]);


  const adjustmentScopeReady = !!verifiedAdjustmentScope && !!snapshot && !!csrfToken &&
    verifiedAdjustmentScope.bankId === snapshot.bank.seed_bank_id &&
    verifiedAdjustmentScope.role === role && verifiedAdjustmentScope.actorId === actorId &&
    verifiedAdjustmentScope.demoProfile === demoProfile && verifiedAdjustmentScope.workspaceEpoch === workspaceEpoch;

  function handleTabKeyDown(e: React.KeyboardEvent, idx: number) {
    if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
      e.preventDefault();
      const next = e.key === "ArrowRight" ? (idx + 1) % TABS.length : (idx - 1 + TABS.length) % TABS.length;
      setActiveTab(TABS[next].id);
      tabRefs.current[next]?.focus();
    }
  }

  return (
    <div>
      <div className="synthetic-banner" role="alert">
        {t("banner.synthetic", "SYNTHETIC CANDIDATE ONLY — Real Astra M1-M4 Engine on Isolated Synthetic Data (Not Production)")}
      </div>

      <header className="topbar">
        <div>
          <h1>{t("app.title", "VithaiGuard — Community Seed Bank")}</h1>
          <small>v0.8.8 Offline Localhost · Astra 1.0.0-review + Neon v0.2.1 DDL</small>
        </div>
        <div className="toolbar" style={{ marginBottom: 0 }}>
          <span id="role-badge" className="badge">{t("auth.role_label", "Role")}: {role}</span>
          <button id="lang-toggle" className="btn btn-secondary" type="button" onClick={toggleLang}>
            {lang === "en" ? "தமிழ்" : "English"}
          </button>
        </div>
      </header>

      <nav className="tabs" role="tablist" aria-label={t("nav.aria_label", "Main Navigation")}>
        {TABS.map((tab, idx) => (
          <button
            key={tab.id}
            ref={(el) => { tabRefs.current[idx] = el; }}
            role="tab"
            type="button"
            data-tab={tab.id}
            aria-selected={activeTab === tab.id}
            onClick={() => setActiveTab(tab.id)}
            onKeyDown={(e) => handleTabKeyDown(e, idx)}
          >
            {t(tab.i18nKey, tab.fallback)}
          </button>
        ))}
      </nav>

      <main>
        <AuthBar role={role} csrfToken={csrfToken} t={t} onAuthChange={handleAuthChange} onNotify={notify} />
        <div id="status-banner" className={`alert ${statusIsErr ? "alert-error" : "alert-info"}`} role="status" aria-live="polite">
          {statusMsg || t("auth.initial_prompt", "Authenticate with your single-use localhost launcher token.")}
        </div>

        {activeTab === "dashboard" && <DashboardWorkspace snapshot={snapshot} t={t} />}
        {activeTab === "inventory" && (
          <InventoryWorkspace scopeReady={adjustmentScopeReady} snapshot={snapshot} role={role} actorId={actorId} csrfToken={csrfToken} demoProfile={demoProfile} workspaceEpoch={workspaceEpoch} t={t} onRefresh={refreshSnapshot} onNotify={notify} />
        )}
        {activeTab === "distribution" && (
          <DistributionWorkspace snapshot={snapshot} role={role} csrfToken={csrfToken} t={t} onRefresh={refreshSnapshot} onNotify={notify} />
        )}
        {activeTab === "planning" && (
          <PlanningWorkspace snapshot={snapshot} role={role} csrfToken={csrfToken} t={t} onNotify={notify} />
        )}
        {activeTab === "reports" && (
          <ReportsSystemWorkspace
            role={role}
            csrfToken={csrfToken}
            t={t}
            onRefresh={refreshSnapshot}
            onNotify={notify}
            backupIdentity={backupIdentity}
            onBackupIdentityChange={setBackupIdentity}
          />
        )}
      </main>
    </div>
  );
}
