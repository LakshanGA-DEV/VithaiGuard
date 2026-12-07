/* VithaiGuard Integrated Candidate UI (v0.5.0) — Safe DOM APIs Only, Live /v1/* APIs */
(function () {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";
  const state = { lang: "en", dict: {}, csrf: null, role: "unauthenticated", snapshot: null, search: "", filter: "ALL" };

  function el(tag, attrs, text) {
    const n = document.createElement(tag);
    if (attrs) Object.entries(attrs).forEach(([k, v]) => n.setAttribute(k, String(v)));
    if (text !== undefined && text !== null) n.textContent = String(text);
    return n;
  }

  function svgEl(tag, attrs, text) {
    const n = document.createElementNS(SVG_NS, tag);
    if (attrs) Object.entries(attrs).forEach(([k, v]) => n.setAttribute(k, String(v)));
    if (text !== undefined && text !== null) n.textContent = String(text);
    return n;
  }

  function setStatus(msg, isErr) {
    const b = document.getElementById("status-banner");
    b.className = isErr ? "alert alert-error" : "alert alert-info";
    b.textContent = msg;
  }

  function fmtG(g) {
    return new Intl.NumberFormat(state.lang === "ta" ? "ta-IN" : "en-IN").format(Number(g || 0)) + " g";
  }

  function t(k, fb) { return state.dict[k] || fb || k; }

  async function api(path, opts) {
    const headers = Object.assign({ "Content-Type": "application/json" }, (opts && opts.headers) || {});
    if (state.csrf) headers["X-VG-CSRF"] = state.csrf;
    const res = await fetch(path, Object.assign({ credentials: "same-origin" }, opts, { headers }));
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const msg = (data.detail && data.detail.message) || data.detail || `HTTP ${res.status}`;
      throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
    }
    return data;
  }

  async function loadLocale(lang) {
    try {
      const res = await fetch("/v1/locales/" + encodeURIComponent(lang));
      if (res.ok) {
        state.dict = await res.json();
        state.lang = lang;
        document.documentElement.lang = lang;
        document.querySelectorAll("[data-i18n]").forEach((n) => {
          const k = n.getAttribute("data-i18n");
          if (state.dict[k]) n.textContent = state.dict[k];
        });
        renderAll();
      }
    } catch (e) { setStatus("Locale error: " + e.message, true); }
  }

  async function refreshSnapshot() {
    try {
      state.snapshot = await api("/v1/snapshot", { method: "GET" });
      renderAll();
      setStatus("Connected to real VithaiGuard backend (rev v" + state.snapshot.bank.global_revision + ").", false);
    } catch (e) {
      setStatus(e.message, true);
    }
  }

  function buildTable(headers, rowsData) {
    const tbl = el("table");
    const thead = el("thead");
    const hr = el("tr");
    headers.forEach((h) => hr.append(el("th", null, h)));
    thead.append(hr);
    const tbody = el("tbody");
    rowsData.forEach((cells) => {
      const tr = el("tr");
      cells.forEach((c) => {
        const td = el("td");
        if (c instanceof Node) td.append(c);
        else td.textContent = String(c);
        tr.append(td);
      });
      tbody.append(tr);
    });
    tbl.append(thead, tbody);
    return tbl;
  }

  function renderAll() {
    if (!state.snapshot) return;
    const lots = state.snapshot.lots || [];
    const reserves = (state.snapshot.reserves || []).filter((r) => r.is_active);
    const loans = state.snapshot.loans || [];
    const rev = state.snapshot.bank ? state.snapshot.bank.global_revision : 0;

    const phys = lots.reduce((a, b) => a + Number(b.physical_mass_grams || 0), 0);
    const elig = lots.reduce((a, b) => a + Number(b.eligible_unreserved_grams || 0), 0);
    const resG = reserves.reduce((a, b) => a + Number(b.reserve_grams || 0), 0);

    const kpiWrap = document.getElementById("kpi-container");
    kpiWrap.replaceChildren(
      ...[
        [t("kpi.physical_mass", "Total Physical Mass"), fmtG(phys)],
        [t("kpi.eligible_stock", "Eligible Unreserved Stock"), fmtG(elig)],
        [t("kpi.protected_reserve", "Fixed Emergency Reserve"), fmtG(resG)],
        [t("kpi.open_loans", "Open Seed Loans"), String(loans.length)],
        [t("kpi.revision", "Ledger Revision"), "v" + rev],
      ].map(([lbl, val]) => {
        const c = el("div", { class: "card" });
        c.append(el("div", { class: "kpi-label" }, lbl), el("div", { class: "kpi-value" }, val));
        return c;
      })
    );

    const chartWrap = document.getElementById("inventory-chart");
    const maxV = Math.max(1, ...lots.map((l) => Number(l.physical_mass_grams || 0)));
    const h = lots.length * 40 + 20;
    const svg = svgEl("svg", { role: "img", "aria-label": "Lot Physical vs Eligible Stock", width: "100%", height: h, viewBox: `0 0 600 ${h}` });
    lots.forEach((l, i) => {
      const y = i * 40 + 12;
      const wp = Math.round((Number(l.physical_mass_grams || 0) / maxV) * 320);
      const we = Math.round((Number(l.eligible_unreserved_grams || 0) / maxV) * 320);
      svg.append(
        svgEl("text", { x: 0, y: y + 12, "font-size": 12, fill: "#eaf6f0" }, l.lot_code),
        svgEl("rect", { x: 110, y, width: wp, height: 14, rx: 3, fill: "#1f3a30" }),
        svgEl("rect", { x: 110, y, width: we, height: 14, rx: 3, fill: "#34d399" }),
        svgEl("text", { x: 118 + wp, y: y + 12, "font-size": 11, fill: "#a9c4b8" }, `${fmtG(l.eligible_unreserved_grams)} / ${fmtG(l.physical_mass_grams)}`)
      );
    });
    chartWrap.replaceChildren(svg);

    const q = state.search.toLowerCase();
    const filteredLots = lots.filter((l) => (state.filter === "ALL" || l.distribution_eligibility === state.filter) && (!q || l.lot_code.toLowerCase().includes(q)));
    document.getElementById("lots-table-wrap").replaceChildren(
      buildTable(["Lot", "Variety", "Status", "Physical", "Eligible", "Expiry"], filteredLots.map((l) => [
        el("strong", null, l.lot_code), l.variety_id,
        el("span", { class: l.distribution_eligibility === "ELIGIBLE" ? "badge badge-eligible" : "badge badge-quarantined" }, l.distribution_eligibility),
        fmtG(l.physical_mass_grams), fmtG(l.eligible_unreserved_grams), l.expiry_date_local || "—"
      ]))
    );

    document.getElementById("requests-table-wrap").replaceChildren(
      buildTable(["Request", "Group", "Requested", "Minimum", "Status"], (state.snapshot.requests || []).map((r) => [
        r.request_id, r.anonymous_group_code, fmtG(r.requested_grams), fmtG(r.approved_min_grams), el("span", { class: "badge badge-draft" }, r.request_status)
      ]))
    );

    document.getElementById("loans-table-wrap").replaceChildren(
      loans.length
        ? buildTable(["Loan", "Request", "Lot", "Issued", "Contractual Due", "Status"], loans.map((ln) => [
            ln.loan_id, ln.request_id, ln.lot_id, fmtG(ln.issued_grams), fmtG(ln.contractual_due_grams), ln.loan_status
          ]))
        : el("p", null, "No seed loans issued yet.")
    );

    const props = state.snapshot.proposals || [];
    const propWrap = document.getElementById("proposals-list");
    propWrap.replaceChildren(
      ...(props.length ? props.map((p) => {
        const card = el("div", { class: "card" });
        card.append(el("strong", null, p.proposal_id), document.createTextNode(` · ${p.proposal_status} · ${p.solver_status} · rev v${p.snapshot_revision}`));
        if (p.proposal_status === "DRAFT") {
          const btn = el("button", { class: "btn", type: "button", style: "margin-left:12px;" }, t("action.approve_allocation", "Approve & Issue"));
          btn.addEventListener("click", async () => {
            try {
              await api(`/v1/planning/allocation/${encodeURIComponent(p.proposal_id)}/approve`, {
                method: "POST",
                headers: { "Idempotency-Key": "ui-approve-" + p.proposal_id + "-" + Date.now() },
                body: JSON.stringify({ expectedRevision: p.snapshot_revision, reason: "Coordinator UI approval" }),
              });
              await refreshSnapshot();
            } catch (e) { setStatus(e.message, true); }
          });
          card.append(btn);
        }
        return card;
      }) : [el("p", null, "No allocation proposals drafted yet.")])
    );

    const audit = state.snapshot.auditEvents || [];
    document.getElementById("audit-table-wrap").replaceChildren(
      audit.length
        ? buildTable(["UTC", "Role", "Action", "Entity"], audit.map((a) => [a.event_timestamp_utc, a.actor_role, a.action_type, a.entity_id]))
        : el("p", null, "No audit events recorded yet.")
    );
  }

  document.querySelectorAll("nav.tabs button").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("nav.tabs button").forEach((b) => b.setAttribute("aria-selected", "false"));
      document.querySelectorAll("main .panel").forEach((p) => p.classList.remove("active"));
      btn.setAttribute("aria-selected", "true");
      document.getElementById("tab-" + btn.getAttribute("data-tab")).classList.add("active");
    });
  });

  document.getElementById("lang-toggle").addEventListener("click", () => loadLocale(state.lang === "en" ? "ta" : "en"));
  document.getElementById("lot-search").addEventListener("input", (e) => { state.search = e.target.value; renderAll(); });
  document.getElementById("lot-filter").addEventListener("change", (e) => { state.filter = e.target.value; renderAll(); });

  document.getElementById("btn-exchange").addEventListener("click", async () => {
    try {
      const tok = document.getElementById("inp-launcher-token").value.trim();
      const res = await api("/v1/auth/exchange", { method: "POST", body: JSON.stringify({ launcherToken: tok }) });
      state.csrf = res.csrfToken;
      state.role = res.role;
      document.getElementById("role-badge").textContent = "Role: " + state.role;
      await refreshSnapshot();
    } catch (e) { setStatus(e.message, true); }
  });

  document.getElementById("btn-unlock").addEventListener("click", async () => {
    try {
      const role = document.getElementById("sel-role").value;
      const cred = document.getElementById("inp-role-cred").value;
      const res = await api("/v1/auth/unlock", { method: "POST", body: JSON.stringify({ role, credential: cred }) });
      state.role = res.role;
      document.getElementById("role-badge").textContent = "Role: " + state.role;
      setStatus("Unlocked role: " + state.role, false);
    } catch (e) { setStatus(e.message, true); }
  });

  document.getElementById("btn-draft-m2").addEventListener("click", async () => {
    try {
      const res = await api("/v1/planning/allocation/draft", { method: "POST", body: JSON.stringify({}) });
      document.getElementById("planning-summary").textContent =
        `Astra M2 (${res.result.status}): Proposal ${res.proposalId}, equity=${res.result.metrics.minFulfillmentRatio}, reasons=${(res.result.reasonCodes || []).join(", ")}`;
      await refreshSnapshot();
    } catch (e) { setStatus(e.message, true); }
  });

  document.getElementById("btn-preview-m3").addEventListener("click", async () => {
    try {
      const res = await api("/v1/planning/reserve/preview", { method: "GET" });
      document.getElementById("planning-summary").textContent =
        `Astra M3 Reserve Preview: allocatable=${res.result.allocatableGrams} g, reserve=${res.result.reserveGrams} g, deficit=${res.result.preExistingReserveDeficitGrams} g`;
    } catch (e) { setStatus(e.message, true); }
  });

  document.getElementById("btn-export-csv").addEventListener("click", () => { window.location.href = "/v1/exports/inventory.csv"; });
  document.getElementById("btn-backup").addEventListener("click", async () => {
    try {
      const bk = await api("/v1/recovery/backup", { method: "POST" });
      document.getElementById("recovery-status").textContent = `Backup created: ${bk.backupFile} (SHA-256: ${bk.sha256.slice(0, 16)}...) · Encryption: ${bk.encryptionStatus}`;
    } catch (e) { setStatus(e.message, true); }
  });

  loadLocale("en");
})();

/* === VithaiGuard v0.6.0 Connected Integrity, Regeneration, 8-Template Import & Settings Panels === */
(function () {
  if (typeof document === "undefined") return;
  function vgEl(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  async function vgFetchJson(url, opts) {
    var r = await fetch(url, Object.assign({ credentials: "same-origin" }, opts || {}));
    var body = await r.json().catch(function () { return {}; });
    if (!r.ok) throw new Error((body.detail && body.detail.message) || r.statusText);
    return body;
  }

  function attachV06Panels() {
    var host = document.getElementById("workspace-root") || document.body;
    if (!host || document.getElementById("vg-v06-ops-panel")) return;

    var sec = vgEl("section", "vg-card vg-v06-panel");
    sec.id = "vg-v06-ops-panel";
    sec.setAttribute("aria-label", "VithaiGuard v0.6.0 Integrity and Settings");

    var h = vgEl("h2", "", "Operational Integrity, Audit Verification & System Settings (v0.6.0)");
    sec.appendChild(h);

    var statusOut = vgEl("pre", "vg-code-out", "Click a button below to query live /v1/audit/verify, /v1/settings, or /v1/regeneration/reservations.");
    statusOut.setAttribute("aria-live", "polite");

    var btnRow = vgEl("div", "vg-btn-row");

    var btnVerify = vgEl("button", "vg-btn", "Verify Audit Chain & OA-G01–G11");
    btnVerify.type = "button";
    btnVerify.addEventListener("click", async function () {
      try {
        var res = await vgFetchJson("/v1/audit/verify");
        statusOut.textContent = JSON.stringify(res, null, 2);
      } catch (e) {
        statusOut.textContent = "Error: " + e.message;
      }
    });

    var btnSettings = vgEl("button", "vg-btn", "Load Settings & Policy Blockers");
    btnSettings.type = "button";
    btnSettings.addEventListener("click", async function () {
      try {
        var res = await vgFetchJson("/v1/settings");
        statusOut.textContent = JSON.stringify(res, null, 2);
      } catch (e) {
        statusOut.textContent = "Error: " + e.message;
      }
    });

    var btnRegen = vgEl("button", "vg-btn", "List Regeneration Reservations");
    btnRegen.type = "button";
    btnRegen.addEventListener("click", async function () {
      try {
        var res = await vgFetchJson("/v1/regeneration/reservations");
        statusOut.textContent = JSON.stringify(res, null, 2);
      } catch (e) {
        statusOut.textContent = "Error: " + e.message;
      }
    });

    btnRow.appendChild(btnVerify);
    btnRow.appendChild(btnSettings);
    btnRow.appendChild(btnRegen);
    sec.appendChild(btnRow);
    sec.appendChild(statusOut);
    host.appendChild(sec);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", attachV06Panels);
  } else {
    attachV06Panels();
  }
})();

/* v0.7.0 Keyboard Accessibility (WAI-ARIA Tabs) & Policy Gate Indicator */
(function () {
  function attachV07Enhancements() {
    var tabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"]'));
    tabs.forEach(function (tab, idx) {
      tab.setAttribute("data-v07-a11y-keydown", "1");
      tab.addEventListener("keydown", function (e) {
        if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
          e.preventDefault();
          var next = e.key === "ArrowRight" ? (idx + 1) % tabs.length : (idx - 1 + tabs.length) % tabs.length;
          tabs[next].focus();
          tabs[next].click();
        }
      });
    });
    var planning = document.getElementById("tab-planning");
    if (planning && !document.getElementById("v07-policy-gate-card")) {
      var card = document.createElement("div");
      card.id = "v07-policy-gate-card";
      card.className = "card";
      var h = document.createElement("h3");
      h.textContent = "Unapproved Policy Gate (C05 / B-PART — Isolated Synthetic Only)";
      var p = document.createElement("p");
      p.textContent = "Ordinary production return-settlement and partial cumulative allocation remain fail-closed pending Project Lead sign-off.";
      var b1 = document.createElement("button");
      b1.type = "button";
      b1.className = "btn btn-secondary";
      b1.disabled = true;
      b1.setAttribute("aria-disabled", "true");
      b1.textContent = "Production C05 Return Settlement (Locked — Approval Required)";
      var b2 = document.createElement("button");
      b2.type = "button";
      b2.className = "btn btn-secondary";
      b2.disabled = true;
      b2.setAttribute("aria-disabled", "true");
      b2.style.marginLeft = "8px";
      b2.textContent = "Production B-PART Allocation (Locked — Approval Required)";
      card.appendChild(h);
      card.appendChild(p);
      card.appendChild(b1);
      card.appendChild(b2);
      planning.appendChild(card);
    }
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", attachV07Enhancements);
  } else {
    attachV07Enhancements();
  }
})();
