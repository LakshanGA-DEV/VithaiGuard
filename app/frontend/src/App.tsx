import React, { useCallback, useEffect, useRef, useState } from "react";
import { vithaiApi } from "./api/client";
import { AuthBar } from "./components/AuthBar";
import { DashboardWorkspace, currentSeasonId, type SimulationRun } from "./components/DashboardWorkspace";
import { Icon, VillageArt, type IconName } from "./components/icons";
import { DistributionWorkspace } from "./components/DistributionWorkspace";
import { InventoryWorkspace } from "./components/InventoryWorkspace";
import { PlanningWorkspace } from "./components/PlanningWorkspace";
import { ReportsSystemWorkspace, type BackupIdentityState } from "./components/ReportsSystemWorkspace";
import { SeedCareWorkspace } from "./components/SeedCareWorkspace";
import { useLocale } from "./i18n/useLocale";
import { codeLabel, errorText } from "./components/ui";
import type { OperationalSnapshot, UserRole } from "./types/api";

type TabId = "dashboard" | "inventory" | "distribution" | "planning" | "care" | "reports";
const TABS: Array<{ id: TabId; i18nKey: string; fallback: string; icon: IconName }> = [
  { id: "dashboard", i18nKey: "nav.dashboard", fallback: "Dashboard", icon: "home" },
  { id: "inventory", i18nKey: "nav.inventory", fallback: "Inventory & Quality", icon: "ledger" },
  { id: "distribution", i18nKey: "nav.distribution", fallback: "Distribution & Loans", icon: "loans" },
  { id: "planning", i18nKey: "nav.planning", fallback: "Planning & Conservation", icon: "intelligence" },
  { id: "care", i18nKey: "nav.care", fallback: "Seed Care & Knowledge", icon: "sprout" },
  { id: "reports", i18nKey: "nav.reports", fallback: "Reports & System", icon: "reports" },
];

export default function App() {
  const { lang, t, toggleLang } = useLocale();
  const tRef = useRef(t);
  tRef.current = t;
  const [role, setRole] = useState<UserRole>("unauthenticated");
  const [csrfToken, setCsrfToken] = useState("");
  const [activeTab, setTab] = useState<TabId>("dashboard");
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
  // Completed shortage simulations (newest first), kept in memory for the dashboard panels.
  const [simulationRuns, setSimulationRuns] = useState<SimulationRun[]>([]);
  const addSimulationRun = useCallback((run: SimulationRun) => {
    setSimulationRuns((prev) => [run, ...prev].slice(0, 3));
  }, []);

  const notify = useCallback((msg: string, isErr = false) => {
    setStatusMsg(msg);
    setStatusIsErr(isErr);
  }, []);

  // A message belongs to the screen and language it was written for.
  const setActiveTab = useCallback((tab: TabId) => {
    setTab(tab);
    notify("");
  }, [notify]);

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
        refreshSnapshot().catch((e) => notify(errorText(tRef.current, e, "Snapshot failed"), true));
      } else {
        setSnapshot(null);
        setSimulationRuns([]);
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
    if (e.key === "ArrowRight" || e.key === "ArrowLeft" || e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const forward = e.key === "ArrowRight" || e.key === "ArrowDown";
      const next = forward ? (idx + 1) % TABS.length : (idx - 1 + TABS.length) % TABS.length;
      setActiveTab(TABS[next].id);
      tabRefs.current[next]?.focus();
    }
  }

  const activeDef = TABS.find((tab) => tab.id === activeTab) ?? TABS[0];
  const seasonId = snapshot ? currentSeasonId(snapshot) : null;
  const season = snapshot && seasonId ? snapshot.seasons.find((s) => s.season_id === seasonId) : undefined;
  const seasonLabel = season ? `${codeLabel(t, season.season_type ?? season.season_code)} · ${season.season_code}` : "";

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark"><Icon name="logo" size={30} /></span>
          <div>
            <div className="brand-name">VithaiGuard</div>
            <div className="brand-sub">{t("dash.platform", "Community Seed Bank Platform")}</div>
          </div>
        </div>
        <nav className="side-nav" role="tablist" aria-orientation="vertical" aria-label={t("nav.aria_label", "Main Navigation")}>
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
              <Icon name={tab.icon} />
              <span>{t(tab.i18nKey, tab.fallback)}</span>
            </button>
          ))}
        </nav>
        <div className="side-footer">
          <VillageArt />
          <div className="offline-pill">
            <Icon name="check" />
            <div>
              <strong>{t("dash.offline_title", "Offline mode")}</strong>
              <small>{t("dash.offline_sub", "Working locally on this computer")}</small>
            </div>
          </div>
          <a className="about-link" href="/static/landing.html">{t("dash.about", "About VithaiGuard")}</a>
        </div>
      </aside>

      <div className="main-col">
        <div className="synthetic-banner" role="alert">
          {t("banner.synthetic", "SYNTHETIC CANDIDATE ONLY — Real Astra M1-M4 Engine on Isolated Synthetic Data (Not Production)")}
        </div>

        <header className="page-header">
          <div className="page-title">
            <span className="page-icon"><Icon name={activeDef.icon} size={30} /></span>
            <div>
              <h1>{t(activeDef.i18nKey, activeDef.fallback)}</h1>
              <p>
                {t("dash.subtitle", "Forecast · Allocate · Conserve · Regenerate")}
                <span className="version-tag">v0.9.4 · Astra 1.0.0-review</span>
              </p>
            </div>
          </div>
          <div className="header-actions">
            {snapshot && (
              <div className="ctx-card">
                <Icon name="bank" />
                <div>
                  <small>{t("dash.seed_bank", "Community Seed Bank")}</small>
                  <strong>{(lang === "ta" ? snapshot.bank.name_ta : snapshot.bank.name_en) || snapshot.bank.name_en || snapshot.bank.seed_bank_id}</strong>
                </div>
              </div>
            )}
            {seasonLabel && (
              <div className="ctx-card">
                <Icon name="calendar" />
                <div>
                  <small>{t("dash.season_on", "Season on {date}", { date: snapshot?.asOfDateLocal ?? "" })}</small>
                  <strong>{seasonLabel}</strong>
                </div>
              </div>
            )}
            <span id="role-badge" className="badge">{t("auth.role_label", "Role")}: {lang === "ta" ? codeLabel(t, role) : role}</span>
            <button id="lang-toggle" className="btn btn-secondary" type="button" onClick={() => { toggleLang(); notify(""); }}>
              {lang === "en" ? "தமிழ்" : "English"}
            </button>
          </div>
        </header>

      <main>
        <AuthBar role={role} csrfToken={csrfToken} t={t} onAuthChange={handleAuthChange} onNotify={notify} />
        <div id="status-banner" className={`alert ${statusIsErr ? "alert-error" : "alert-info"}`} role="status" aria-live="polite">
          {statusMsg || (role === "unauthenticated"
            ? t("auth.initial_prompt", "Sign in with the one-time start code to begin.")
            : t("status.ready", "Ready. All records are saved on this computer."))}
        </div>

        {activeTab === "dashboard" && <DashboardWorkspace onNavigate={setActiveTab} snapshot={snapshot} simulationRuns={simulationRuns} t={t} />}
        {activeTab === "inventory" && (
          <InventoryWorkspace scopeReady={adjustmentScopeReady} snapshot={snapshot} role={role} actorId={actorId} csrfToken={csrfToken} demoProfile={demoProfile} workspaceEpoch={workspaceEpoch} t={t} onRefresh={refreshSnapshot} onNotify={notify} />
        )}
        {activeTab === "distribution" && (
          <DistributionWorkspace snapshot={snapshot} role={role} csrfToken={csrfToken} t={t} onRefresh={refreshSnapshot} onNotify={notify} />
        )}
        {activeTab === "planning" && (
          <PlanningWorkspace snapshot={snapshot} role={role} csrfToken={csrfToken} t={t} onRefresh={refreshSnapshot} onNotify={notify} onSimulationResult={addSimulationRun} />
        )}
        {activeTab === "care" && <SeedCareWorkspace snapshot={snapshot} role={role} csrfToken={csrfToken} t={t} onNotify={notify} />}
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
    </div>
  );
}
