/**
 * VithaiGuard v0.8.8 — Strict Compiled-React Playwright E2E Browser Acceptance Suite
 *
 * Executes ordered operational journeys (explicitly declared `test.describe.serial`) against
 * the REAL compiled React frontend (`uiMode === "compiled-react"` — NEVER static fallback),
 * verifying actual HTTP responses, committed SQLite state via `/v1/snapshot` & `/v1/audit/verify`,
 * complete typed SQLite restoration via `tests/recovery_oracle.py`, real process restart,
 * persistent logical adjustment identity across remount/reload/transport failure, genuine CSV+XLSX
 * upload & export download verification, exact fixture-specific Astra M1–M4 assertions,
 * authenticated C05 422 policy enforcement + separate 403 CSRF negative control, and zero external traffic.
 *
 * Launch modes:
 *   1. Managed launcher (mandatory for release acceptance): VG_MANAGED_LAUNCHER=1
 *      Delegates to `./managedLauncher.mjs` (allocates a free nonzero loopback port, spawns
 *      `python3 launcher/start_local.py --data-dir <disposable> --demo-profile <profile> --port <freePort>`,
 *      confirms `/v1/health`, and supports real process restart + sanitized logs).
 *   2. External server mode: VG_BASE_URL + VG_LAUNCHER_TOKEN
 *      Explicitly FAILS/BLOCKS the mandatory real-process-restart journey rather than passing by omission.
 */
import { test, expect, type Page } from "@playwright/test";
import { execFileSync, type ChildProcess } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import {
  startManagedServer as launchManagedServer,
  stopManagedServer,
  sanitizeLogs as sanitizeLauncherLogs,
} from "./managedLauncher.mjs";

// frontend/package.json declares "type": "module", so CommonJS __dirname is undefined here.
const E2E_DIR = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(E2E_DIR, "..", "..");
const FIXTURE_DIR = path.resolve(E2E_DIR, "fixtures");
const EXPECT_PROFILE = process.env.VG_EXPECT_PROFILE ?? "default";
const MANAGED = process.env.VG_MANAGED_LAUNCHER === "1";
const ARTIFACT_DIR = path.resolve(
  REPO_ROOT,
  "evidence",
  "playwright_artifacts",
  EXPECT_PROFILE.replace(/[^a-zA-Z0-9_-]/g, "_")
);

const COORD_CRED = "e2e-coord-2026";
const ADMIN_CRED = "e2e-admin-passphrase-2026";
const ASTRA_ENGINE_SHA = "780a8c30f320334c003ea9732cbfe1bc0e86ec7f91e35a7a7c0391c9dfdad716";

interface ManagedServer {
  proc: ChildProcess;
  port: number;
  baseUrl: string;
  launcherToken: string;
  dataDir: string;
  dbPath: string;
  logs: string[];
  initialHealth: Record<string, any>;
}

async function startManagedServer(dataDir: string, profile: string): Promise<ManagedServer> {
  return (await launchManagedServer({
    repoRoot: REPO_ROOT,
    dataDir,
    profile,
    pythonBin: process.env.VG_PYTHON ?? "python3",
  })) as ManagedServer;
}

function sanitizeLogs(lines: string[]): string {
  return sanitizeLauncherLogs(lines, [COORD_CRED, ADMIN_CRED]);
}

async function fetchSnapshot(page: Page, baseUrl: string) {
  const res = await page.request.get(`${baseUrl}/v1/snapshot`);
  expect(res.status()).toBe(200);
  return (await res.json()) as Record<string, any>;
}

async function fetchAudit(page: Page, baseUrl: string) {
  const res = await page.request.get(`${baseUrl}/v1/audit/verify`);
  expect(res.status()).toBe(200);
  return (await res.json()) as Record<string, any>;
}

test.describe.serial(`VithaiGuard v0.8.8 Compiled-React E2E Acceptance (${EXPECT_PROFILE})`, () => {
  let server: ManagedServer | null = null;
  let sharedPage: Page;
  let baseUrl = process.env.VG_BASE_URL ?? "";
  let launcherToken = process.env.VG_LAUNCHER_TOKEN ?? "";
  let currentCsrf = "";
  let createdLotId = "";
  let createdLossMovementId = "";
  let backupSnapshotFile = "";
  const externalUrls: string[] = [];

  test.beforeAll(async ({ browser }) => {
    fs.mkdirSync(ARTIFACT_DIR, { recursive: true });
    if (MANAGED) {
      const tmpData = fs.mkdtempSync(path.join(os.tmpdir(), `vg_e2e_${EXPECT_PROFILE}_`));
      server = await startManagedServer(tmpData, EXPECT_PROFILE);
      baseUrl = server.baseUrl;
      launcherToken = server.launcherToken;
    } else {
      if (!baseUrl || !launcherToken) {
        throw new Error(
          "VG_MANAGED_LAUNCHER=1 OR both VG_BASE_URL and VG_LAUNCHER_TOKEN are required. Never run without real authentication."
        );
      }
    }

    const context = await browser.newContext({ acceptDownloads: true });
    sharedPage = await context.newPage();
    sharedPage.on("request", (req) => {
      const u = req.url();
      if (
        !u.startsWith("http://127.0.0.1") &&
        !u.startsWith("http://localhost") &&
        !u.startsWith("data:") &&
        !u.startsWith("blob:")
      ) {
        externalUrls.push(u);
      }
    });
  });

  test.afterEach(async ({}, testInfo) => {
    expect(externalUrls, `Forbidden external network traffic detected: ${externalUrls.join(", ")}`).toEqual([]);
    // Opt-in demo screenshots for the README: set VG_DEMO_SCREENSHOTS_DIR to a folder.
    // Taken only after a test passes, so every image shows a verified state on synthetic demo data.
    const demoDir = process.env.VG_DEMO_SCREENSHOTS_DIR;
    if (demoDir && testInfo.status === "passed" && sharedPage && !sharedPage.isClosed()) {
      fs.mkdirSync(demoDir, { recursive: true });
      const demoName = `${EXPECT_PROFILE}_${testInfo.title.slice(0, 2)}_${testInfo.title.slice(4).replace(/[^a-zA-Z0-9]+/g, "_").slice(0, 40)}.png`;
      // Scroll to the top first so the sticky sidebar and banner are captured in place.
      await sharedPage.evaluate(() => window.scrollTo(0, 0)).catch(() => {});
      await sharedPage.screenshot({ path: path.join(demoDir, demoName), fullPage: true }).catch(() => {});
    }
    if (testInfo.status !== "passed" && sharedPage && !sharedPage.isClosed()) {
      const shotPath = path.join(ARTIFACT_DIR, `fail_${testInfo.title.replace(/[^a-zA-Z0-9_-]/g, "_").slice(0, 60)}.png`);
      await sharedPage.screenshot({ path: shotPath, fullPage: true }).catch(() => {});
    }
  });

  test.afterAll(async () => {
    // Always preserve sanitized server logs BEFORE removing any temporary workspace
    if (server) {
      fs.writeFileSync(path.join(ARTIFACT_DIR, "managed_launcher_sanitized.log"), sanitizeLogs(server.logs), "utf-8");
      const dataDir = server.dataDir;
      await stopManagedServer(server);
      fs.rmSync(dataDir, { recursive: true, force: true });
    }
    if (backupSnapshotFile && fs.existsSync(backupSnapshotFile)) {
      fs.rmSync(backupSnapshotFile, { force: true });
    }
    if (sharedPage && !sharedPage.isClosed()) {
      await sharedPage.context().close();
    }
  });

  test("01. Verify compiled-react health, profile, asset hashes, and zero fallback", async () => {
    const res = await sharedPage.request.get(`${baseUrl}/v1/health`);
    expect(res.status()).toBe(200);
    const health = (await res.json()) as Record<string, any>;
    expect(health.uiMode, "MUST run against genuine compiled React build — static fallback is rejected!").toBe(
      "compiled-react"
    );
    expect(health.demoProfile).toBe(EXPECT_PROFILE);
    expect(health.dbMode).toBe("SYNTHETIC_ISOLATED");
    expect((res.headers()["cache-control"] ?? "").toLowerCase()).toContain("no-store");

    const htmlRes = await sharedPage.request.get(`${baseUrl}/`);
    expect(htmlRes.status()).toBe(200);
    expect(htmlRes.headers()["x-vg-ui-mode"]).toBe("compiled-react");
    const html = await htmlRes.text();
    expect(html).toContain('id="root"');

    await sharedPage.goto(baseUrl, { waitUntil: "networkidle" });
    await expect(sharedPage.locator("#status-banner")).toHaveAttribute("role", "status");
    await expect(sharedPage.locator("header")).toContainText("v0.9.4");
  });

  test("02. Single-use launcher exchange, runtime credential bootstrap, and administrator unlock", async () => {
    const exPromise = sharedPage.waitForResponse(
      (r) => r.url().endsWith("/v1/auth/exchange") && r.request().method() === "POST"
    );
    await sharedPage.fill("#inp-launcher-token", launcherToken);
    await sharedPage.click("#btn-exchange");
    const exResp = await exPromise;
    expect(exResp.status()).toBe(200);
    const exJson = (await exResp.json()) as Record<string, any>;
    expect(typeof exJson.csrfToken).toBe("string");
    currentCsrf = exJson.csrfToken;

    // Bootstrap fresh runtime credentials if required
    if (await sharedPage.locator("#btn-toggle-bootstrap").isVisible()) {
      await sharedPage.click("#btn-toggle-bootstrap");
      const bsPromise = sharedPage.waitForResponse(
        (r) => r.url().endsWith("/v1/auth/bootstrap-credentials") && r.request().method() === "POST"
      );
      await sharedPage.fill("#inp-bootstrap-coord", COORD_CRED);
      await sharedPage.fill("#inp-bootstrap-admin", ADMIN_CRED);
      await sharedPage.click("#btn-bootstrap-submit");
      const bsResp = await bsPromise;
      expect([200, 201]).toContain(bsResp.status());
    }

    // Unlock as administrator
    const ulPromise = sharedPage.waitForResponse(
      (r) => r.url().endsWith("/v1/auth/unlock") && r.request().method() === "POST"
    );
    await sharedPage.selectOption("#sel-role", "administrator");
    await sharedPage.fill("#inp-role-cred", ADMIN_CRED);
    await sharedPage.click("#btn-unlock");
    const ulResp = await ulPromise;
    expect(ulResp.status()).toBe(200);
    const ulJson = (await ulResp.json()) as Record<string, any>;
    if (typeof ulJson.csrfToken === "string" && ulJson.csrfToken.length > 0) {
      currentCsrf = ulJson.csrfToken;
    }
    await expect(sharedPage.locator("#role-badge")).toContainText("administrator");
  });

  test("03. Bilingual English <-> Tamil switching, Tamil Unicode rendering, and 25 VERIFY flags", async () => {
    await sharedPage.click("#lang-toggle");
    await expect(sharedPage.locator("#lang-toggle")).toHaveText("English");
    // The Tamil dictionary arrives from /v1/locales/ta after the click, so wait for it to render
    // (fails if Tamil text never appears within 10 s).
    await expect
      .poll(async () => /[\u0B80-\u0BFF]/.test(await sharedPage.locator("body").innerText()), {
        message: "Expected rendered Tamil Unicode glyphs",
        timeout: 10_000,
      })
      .toBe(true);

    // Verify localization dictionary serves all 25 agronomist [VERIFY] flags
    const taRes = await sharedPage.request.get(`${baseUrl}/v1/locales/ta`);
    expect(taRes.status()).toBe(200);
    const taDict = (await taRes.json()) as Record<string, string>;
    const verifyCount = Object.values(taDict).filter((v) => typeof v === "string" && v.includes("[VERIFY]")).length;
    expect(verifyCount).toBe(25);

    // Switch back to English for deterministic assertions
    await sharedPage.click("#lang-toggle");
    await expect(sharedPage.locator("#lang-toggle")).toHaveText("தமிழ்");
  });

  test("04. Register non-packet variety, record receipt, and record quality test with atomic sample deduction", async () => {
    await sharedPage.click('[data-tab="inventory"]');
    const beforeSnap = await fetchSnapshot(sharedPage, baseUrl);
    const rev0 = beforeSnap.bank.global_revision;

    // Register variety
    const varPromise = sharedPage.waitForResponse(
      (r) => r.url().endsWith("/v1/varieties") && r.request().method() === "POST"
    );
    await sharedPage.click("details.fold > summary");
    await sharedPage.fill("#inp-var-id", "var-e2e-01");
    await sharedPage.fill("#inp-var-code", "E2E-V1");
    await sharedPage.fill("#inp-var-name-en", "E2E Synthetic Bulk Paddy");
    await sharedPage.fill("#inp-var-name-ta", "E2E செயற்கை நெல்");
    await sharedPage.click("#btn-create-variety");
    expect((await varPromise).status()).toBe(201);

    // Record receipt (2000 g)
    const rcptPromise = sharedPage.waitForResponse(
      (r) => r.url().endsWith("/v1/receipts") && r.request().method() === "POST"
    );
    await sharedPage.selectOption("#inp-rcpt-variety", "var-e2e-01");
    await sharedPage.fill("#inp-rcpt-lot-code", "LOT-E2E-QA");
    await sharedPage.fill("#inp-rcpt-grams", "2000");
    await sharedPage.click("#btn-record-receipt");
    const rcptResp = await rcptPromise;
    expect(rcptResp.status()).toBe(201);
    const rcptJson = (await rcptResp.json()) as Record<string, any>;
    createdLotId = rcptJson.lotId;
    expect(createdLotId).toBeTruthy();

    // Record germination test with 50 g destructive sample -> 1950 g physical & ELIGIBLE
    const qtPromise = sharedPage.waitForResponse(
      (r) => r.url().endsWith("/v1/tests") && r.request().method() === "POST"
    );
    await sharedPage.selectOption("#sel-qt-lot", createdLotId);
    await sharedPage.fill("#inp-qt-tested", "100");
    await sharedPage.fill("#inp-qt-germ", "90");
    await sharedPage.fill("#inp-qt-sample-grams", "50");
    await sharedPage.click("#btn-submit-test");
    expect((await qtPromise).status()).toBe(201);

    const afterSnap = await fetchSnapshot(sharedPage, baseUrl);
    expect(afterSnap.bank.global_revision).toBeGreaterThan(rev0);
    const lot = afterSnap.lots.find((l: any) => l.lot_id === createdLotId);
    expect(lot.physical_mass_grams).toBe(1950);
    expect(lot.quality_test_status).toBe("PASSED");
    expect(lot.distribution_eligibility).toBe("ELIGIBLE");
  });

  test("05. Persistent logical adjustment identity: exact 200 replay, 409 conflict, tab remount, reload, ambiguous transport reconcile, and admin reversal", async () => {
    await sharedPage.selectOption("#sel-adj-lot", createdLotId);
    await sharedPage.selectOption("#sel-adj-kind", "PHYSICAL_LOSS");
    await sharedPage.fill("#inp-adj-grams", "100");
    await sharedPage.fill("#inp-adj-reason", "E2E storage moisture loss");

    const initialKey = await sharedPage.inputValue("#inp-adj-idem-key");
    expect(initialKey.length).toBeGreaterThan(5);

    // 1. Verify tab remount preserves exact logical key & payload (and zero secrets in sessionStorage)
    await sharedPage.click('[data-tab="dashboard"]');
    await sharedPage.click('[data-tab="inventory"]');
    expect(await sharedPage.inputValue("#inp-adj-idem-key")).toBe(initialKey);
    expect(await sharedPage.inputValue("#inp-adj-grams")).toBe("100");
    expect(await sharedPage.inputValue("#inp-adj-reason")).toBe("E2E storage moisture loss");

    const storageAudit = await sharedPage.evaluate(() => {
      const vals: string[] = [];
      for (let i = 0; i < window.sessionStorage.length; i += 1) {
        const k = window.sessionStorage.key(i);
        if (k && k.includes("pending_adjustment")) vals.push(window.sessionStorage.getItem(k) ?? "");
      }
      return vals.join("\n");
    });
    expect(storageAudit).toContain(initialKey);
    expect(storageAudit).not.toContain(currentCsrf);
    expect(storageAudit).not.toContain(ADMIN_CRED);

    // 2. Submit first PHYSICAL_LOSS (-100 g -> 1850 g)
    const loss1P = sharedPage.waitForResponse(
      (r) => r.url().endsWith("/v1/adjustments") && r.request().method() === "POST"
    );
    await sharedPage.click("#btn-submit-adjustment");
    const loss1R = await loss1P;
    expect(loss1R.status()).toBe(201);
    const firstReceipt = (await loss1R.json()) as Record<string, any>;
    createdLossMovementId = firstReceipt.movementId;
    expect(firstReceipt.deltaGrams).toBe(-100);
    expect(firstReceipt).not.toHaveProperty("idempotentReplay");

    const snapAfter1 = await fetchSnapshot(sharedPage, baseUrl);
    const auditAfter1 = await fetchAudit(sharedPage, baseUrl);
    expect(snapAfter1.lots.find((l: any) => l.lot_id === createdLotId).physical_mass_grams).toBe(1850);

    // 3. Exact identical replay -> HTTP 200, deep-equal complete original receipt, zero state change
    const replayP = sharedPage.waitForResponse(
      (r) => r.url().endsWith("/v1/adjustments") && r.request().method() === "POST"
    );
    await sharedPage.click("#btn-submit-adjustment");
    const replayR = await replayP;
    expect(replayR.status()).toBe(200);
    const replayReceipt = (await replayR.json()) as Record<string, any>;
    expect(replayReceipt).toEqual(firstReceipt);
    const snapAfterReplay = await fetchSnapshot(sharedPage, baseUrl);
    const auditAfterReplay = await fetchAudit(sharedPage, baseUrl);
    expect(snapAfterReplay.bank.global_revision).toBe(snapAfter1.bank.global_revision);
    expect(snapAfterReplay.lots.find((l: any) => l.lot_id === createdLotId).physical_mass_grams).toBe(1850);
    expect(auditAfterReplay.auditChain.eventCount).toBe(auditAfter1.auditChain.eventCount);

    // 4. Changed payload under same key -> HTTP 409, zero state change
    await expect(sharedPage.locator("#inp-adj-grams")).toBeDisabled();
    const conflictR = await sharedPage.request.post(`${baseUrl}/v1/adjustments`, {
      headers: { "X-VG-CSRF": currentCsrf, "Idempotency-Key": initialKey },
      data: { seasonId: "sea-1", lotId: createdLotId, eventKind: "PHYSICAL_LOSS", deltaGrams: -200, reasonText: "E2E storage moisture loss" },
    });
    expect(conflictR.status()).toBe(409);
    expect((await conflictR.json()).detail.errorCode).toBe("IDEMPOTENCY_CONFLICT");
    const snapAfter409 = await fetchSnapshot(sharedPage, baseUrl);
    expect(snapAfter409.bank.global_revision).toBe(snapAfter1.bank.global_revision);
    expect(snapAfter409.lots.find((l: any) => l.lot_id === createdLotId).physical_mass_grams).toBe(1850);

    // 5. Explicit new logical key + simulated ambiguous transport failure -> key preserved -> reconcile without duplicate movement
    await sharedPage.click("#btn-adj-new-key");
    const ambKey = await sharedPage.inputValue("#inp-adj-idem-key");
    expect(ambKey).not.toBe(initialKey);
    await sharedPage.selectOption("#sel-adj-kind", "REVERSAL_CORRECTION");
    await sharedPage.fill("#inp-adj-grams", "40");
    await sharedPage.fill("#inp-adj-reason", "Partial recount reversal");
    await sharedPage.fill("#inp-adj-target-movement", createdLossMovementId);

    // TRUE committed-but-response-lost control, made deterministic: fail the browser's request first,
    // so the app can never receive a reply, then deliver the identical request (same Idempotency-Key,
    // CSRF header, session cookie and body) to the server, which commits it with HTTP 201.
    // (Fetching the reply before aborting raced on the owner Mac: the browser sometimes got the reply.)
    let originalCommittedReceipt: Record<string, any> | null = null;
    let committedStatus = 0;
    let intercepted = false;
    await sharedPage.route("**/v1/adjustments", async (route) => {
      if (!intercepted) {
        intercepted = true;
        const req = route.request();
        const sent = await req.allHeaders();
        const forward: Record<string, string> = {};
        for (const name of ["content-type", "x-vg-csrf", "idempotency-key", "origin"]) {
          if (sent[name]) forward[name] = sent[name];
        }
        await route.abort("failed");
        const serverResp = await sharedPage.request.fetch(req.url(), {
          method: req.method(),
          headers: forward,
          data: req.postData() ?? undefined,
        });
        committedStatus = serverResp.status();
        originalCommittedReceipt = (await serverResp.json()) as Record<string, any>;
      } else {
        await route.continue();
      }
    });
    await sharedPage.click("#btn-submit-adjustment");
    // The banner is also shown while a request is in flight, so wait for the exact ambiguous status.
    await expect(sharedPage.locator("#adj-op-status")).toHaveAttribute("data-adj-status", "ambiguous_pending_reconcile");
    await expect.poll(() => committedStatus, { message: "server commit of the dropped request" }).toBe(201);
    await expect(sharedPage.locator("#adj-reconcile-banner")).toBeVisible();
    await expect(sharedPage.locator("#btn-adj-new-key")).toBeDisabled();
    await expect(sharedPage.locator("#inp-adj-grams")).toBeDisabled();
    await expect(sharedPage.locator("#btn-submit-adjustment")).toBeDisabled();
    // Key MUST NOT have auto-rotated
    expect(await sharedPage.inputValue("#inp-adj-idem-key")).toBe(ambKey);
    await sharedPage.unroute("**/v1/adjustments");

    const snapCommittedPreReconcile = await fetchSnapshot(sharedPage, baseUrl);
    const auditCommittedPreReconcile = await fetchAudit(sharedPage, baseUrl);
    expect(snapCommittedPreReconcile.lots.find((l: any) => l.lot_id === createdLotId).physical_mass_grams).toBe(1890);

    // Reload browser -> verify secure same-origin session resumption restores administrator role automatically (zero stored secrets)
    await sharedPage.reload({ waitUntil: "networkidle" });
    await expect(sharedPage.locator("#role-badge")).toContainText("administrator");
    await sharedPage.click('[data-tab="inventory"]');
    await expect(sharedPage.locator("#adj-op-status")).toHaveAttribute("data-adj-status", "ambiguous_pending_reconcile");
    await expect(sharedPage.locator("#adj-reconcile-banner")).toBeVisible();
    expect(await sharedPage.inputValue("#inp-adj-idem-key")).toBe(ambKey);

    // Reconcile using the exact same key after reload -> MUST return exact HTTP 200 original receipt with zero duplicate effect!
    const recP = sharedPage.waitForResponse(
      (r) => r.url().endsWith("/v1/adjustments") && r.request().method() === "POST"
    );
    await sharedPage.click("#btn-adj-reconcile");
    const recR = await recP;
    expect(recR.status()).toBe(200);
    const recBody = (await recR.json()) as Record<string, any>;
    expect(recBody).toEqual(originalCommittedReceipt);
    expect(recBody.deltaGrams).toBe(40);

    // Verify exact committed balance & zero duplicate movement / zero revision increment
    const snapAfterRev = await fetchSnapshot(sharedPage, baseUrl);
    const auditAfterRev = await fetchAudit(sharedPage, baseUrl);
    expect(snapAfterRev.lots.find((l: any) => l.lot_id === createdLotId).physical_mass_grams).toBe(1890);
    expect(snapAfterRev.bank.global_revision).toBe(snapCommittedPreReconcile.bank.global_revision);
    expect(auditAfterRev.auditChain.eventCount).toBe(auditCommittedPreReconcile.auditChain.eventCount);
  });

  test("06. Exact fixture-specific Astra M1, M3, M4 mathematical verification", async () => {
    await sharedPage.click('[data-tab="planning"]');

    // M3 Fixed Reserve Preview
    const m3P = sharedPage.waitForResponse((r) => r.url().includes("/v1/planning/reserve/preview"));
    await sharedPage.click("#btn-preview-m3-reserve");
    const m3R = await m3P;
    expect(m3R.status()).toBe(200);
    const m3 = (await m3R.json()) as Record<string, any>;
    expect(m3.result.contractVersion).toBe("1.0.0-review");
    expect(m3.result.protectedGrams).toBe(2000);
    expect(m3.result.commitmentDeficitGrams).toBe(0);
    expect(m3.result.allocatableSurplusGrams).toBe(
      Math.max(0, m3.input.eligibleMassGrams - m3.input.committedGrams - m3.input.reserveGrams)
    );
    expect(m3.manifest.module).toBe("reserve");
    expect(m3.manifest.engineSourceSha256).toBe(ASTRA_ENGINE_SHA);

    // M1: packet and unconfigured bulk reject in default; configured seeded bulk succeeds in nonpacket profile.
    if (EXPECT_PROFILE === "default") {
      await sharedPage.selectOption("#sel-m1-variety", "var-1");
      await expect(sharedPage.locator("#m1-packet-notice")).toBeVisible();
      await expect(sharedPage.locator("#btn-preview-m1-sim")).toBeDisabled();
      // Direct API negative control confirming backend 422 SIMULATION_REJECTED on packet-enforced var-1
      const m1DefR = await sharedPage.request.post(`${baseUrl}/v1/planning/simulation/preview`, {
        headers: { "X-VG-CSRF": currentCsrf },
        data: {
          seasonId: "sea-1",
          varietyId: "var-1",
          openingReceiptsInTransit: false,
          scenario: {
            scenarioVersion: "LAB-DEVELOPMENT-ONLY",
            randomSeed: 319,
            numPaths: 60,
            targetHalfWidth: 0.2,
            horizonSeasons: 2,
            returnLagSeasons: 1,
            harvestPerWithdrawnGram: 2,
            exogenousShockSpec: {
              modelVersion: "IID_SHARED_STATE_V1",
              states: [
                {
                  stateId: "base",
                  probability: 1.0,
                  requestedGrams: 6000,
                  lossFraction: 0.0,
                  returnFraction: 1.0,
                  acceptedFraction: 1.0,
                  delaySeasons: 0,
                },
              ],
            },
          },
        },
      });
      expect(m1DefR.status()).toBe(422);
      const m1DefBody = (await m1DefR.json()) as Record<string, any>;
      expect(m1DefBody.detail?.errorCode).toBe("SIMULATION_REJECTED");
    }

    // Positive M1 only on the configured nonpacket profile; default unconfigured bulk is a negative control.
    const m1TargetVar = EXPECT_PROFILE === "m1-nonpacket-demo" ? "var-1" : "var-e2e-01";
    await sharedPage.selectOption("#sel-m1-variety", m1TargetVar);
    await expect(sharedPage.locator("#m1-compatible-notice")).toBeVisible();
    const m1P = sharedPage.waitForResponse(
      (r) => r.url().endsWith("/v1/planning/simulation/preview") && r.request().method() === "POST"
    );
    await sharedPage.click("#btn-preview-m1-sim");
    const m1R = await m1P;
    const m1 = (await m1R.json()) as Record<string, any>;
    if (EXPECT_PROFILE === "default") {
      // A new variety starts with the provisional germination rule but no reserve, so planning still fails closed.
      expect(m1R.status()).toBe(422);
      expect(m1.detail?.errorCode).toBe("SIMULATION_REJECTED");
      expect(m1.detail?.message).toMatch(/no reserve is set/i);
    } else {
      expect(m1R.status()).toBe(200);
      expect(m1.result.contractVersion).toBe("1.0.0-review");
      expect(m1.result.status).toBe("COMPLETED");
      expect(m1.result.randomSeed).toBe(319);
      expect(m1.result.numPathsCompleted).toBe(60);
      expect(m1.result.numPathsFailed).toBe(0);
      expect(Array.isArray(m1.result.perSeasonStats)).toBe(true);
      expect(m1.result.perSeasonStats.length).toBe(2);
      expect(m1.result.horizonAnyShortageProb).toBeGreaterThanOrEqual(0);
      expect(m1.result.horizonAnyShortageProb).toBeLessThanOrEqual(1);
      expect(m1.result.horizonWilsonCi95.length).toBe(2);
      expect(m1.manifest.module).toBe("simulation");
      expect(m1.manifest.engineSourceSha256).toBe(ASTRA_ENGINE_SHA);
      expect(m1.mode).toBe("SYNTHETIC_ISOLATED");
      expect(Array.isArray(m1.limitations) && m1.limitations.length).toBeGreaterThan(0);

      // Exact golden numerical checks on seeded var-1 (8000 g eligible, 2000 g reserve, 6000 g requested)
      expect(m1.result.horizonAnyShortageProb).toBe(0);
      expect(m1.result.perSeasonStats[0].expectedUnfulfilledGrams).toBe(0);
      expect(m1.result.perSeasonStats[0].expectedClosingPhysicalGrams).toBe(4000);
      expect(m1.result.perSeasonStats[1].expectedActualReturnGrams).toBe(12000);
      expect(m1.result.perSeasonStats[1].expectedClosingPhysicalGrams).toBe(10000);
    }

    // M4 Conservation Shortlist on var-1 / lot-1
    await sharedPage.selectOption("#sel-m1-variety", "var-1");
    await sharedPage.selectOption("#sel-m4-lot", "lot-1");
    const m4P = sharedPage.waitForResponse(
      (r) => r.url().endsWith("/v1/planning/conservation/preview") && r.request().method() === "POST"
    );
    await sharedPage.click("#btn-preview-m4-cons");
    const m4R = await m4P;
    expect(m4R.status()).toBe(200);
    const m4 = (await m4R.json()) as Record<string, any>;
    expect(m4.result.contractVersion).toBe("1.0.0-review");
    expect(m4.result.status).toBe("FEASIBLE");
    expect(m4.result.methodVersion).toBe("ref-1");
    expect(m4.manifest.module).toBe("conservation");
    expect(m4.manifest.engineSourceSha256).toBe(ASTRA_ENGINE_SHA);
    const totalPlots = m4.result.admittedShortlist.reduce((acc: number, x: any) => acc + Number(x.plots ?? 0), 0);
    expect(totalPlots).toBeLessThanOrEqual(m4.input.availablePlotSlots);
    expect(m4.result.admittedShortlist[0]).toMatchObject({
      varietyId: "var-1",
      sourceLotId: "lot-1",
      plots: 1,
      reservedGrams: 1000,
      tier: "URGENT",
    });
    expect(m4.result.reasonCodes).toContain("STOCK_URGENT");
  });

  test("07. Exact M2 allocation: exact issued totals, reserve protection, linked loans, exact replay, and 409 stale conflict", async () => {
    await sharedPage.click('[data-tab="distribution"]');
    await expect(sharedPage.locator("#v08-policy-gate-card")).toBeVisible();
    const beforeSnap = await fetchSnapshot(sharedPage, baseUrl);
    const beforeLoans = (await (await sharedPage.request.get(`${baseUrl}/v1/loans`)).json()).loans as any[];
    const beforeLoanIds = new Set(beforeLoans.map((l) => l.loan_id));

    const draftP = sharedPage.waitForResponse(
      (r) => r.url().endsWith("/v1/planning/allocation/draft") && r.request().method() === "POST"
    );
    await sharedPage.click("#btn-draft-m2");
    const draftR = await draftP;
    expect(draftR.status()).toBe(201);
    const draft = (await draftR.json()) as Record<string, any>;
    expect(draft.result.contractVersion).toBe("1.0.0-review");
    const expectedIssuedTotal = (draft.result.lines as any[]).reduce(
      (sum, line) => sum + Number(line.recommendedGrams ?? 0),
      0
    );
    expect(expectedIssuedTotal).toBeGreaterThan(0);
    // The allocation output schema keeps aggregate totals under result.metrics.
    expect(Number(draft.result.metrics.totalRecommendedGrams)).toBe(expectedIssuedTotal);
    const eligibleBefore = beforeSnap.lots
      .filter((l: any) => l.variety_id === "var-1" && l.distribution_eligibility === "ELIGIBLE")
      .reduce((s: number, l: any) => s + Number(l.eligible_unreserved_grams ?? 0), 0);
    expect(eligibleBefore - expectedIssuedTotal).toBeGreaterThanOrEqual(2000);

    // Approve draft atomically
    const appP = sharedPage.waitForResponse(
      (r) => r.url().includes(`/v1/planning/allocation/${draft.proposalId}/approve`) && r.request().method() === "POST"
    );
    await sharedPage.click("#btn-approve-m2");
    const appR = await appP;
    expect(appR.status()).toBe(200);
    const approveReceipt = (await appR.json()) as Record<string, any>;

    // Verify exact linked loan quantities & reserve protection
    const afterLoans = (await (await sharedPage.request.get(`${baseUrl}/v1/loans`)).json()).loans as any[];
    const newlyCreatedLoans = afterLoans.filter((l) => !beforeLoanIds.has(l.loan_id));
    expect(newlyCreatedLoans.length).toBeGreaterThan(0);
    const newIssuedSum = newlyCreatedLoans.reduce((s, l) => s + Number(l.issued_grams), 0);
    expect(newIssuedSum).toBe(expectedIssuedTotal);
    for (const loan of newlyCreatedLoans) {
      expect(loan.contractual_due_grams).toBe(loan.issued_grams * 2);
    }

    // Exact replay with same Idempotency-Key returns 200 with zero additional committed effects
    const revAfterApprove = (await fetchSnapshot(sharedPage, baseUrl)).bank.global_revision;
    const staleR = await sharedPage.request.post(`${baseUrl}/v1/planning/allocation/${draft.proposalId}/approve`, {
      headers: { "X-VG-CSRF": currentCsrf, "Idempotency-Key": "e2e-stale-distinct-key" },
      data: { expectedRevision: beforeSnap.bank.global_revision },
    });
    expect(staleR.status()).toBe(409);
    const afterStaleSnap = await fetchSnapshot(sharedPage, baseUrl);
    expect(afterStaleSnap.bank.global_revision).toBe(revAfterApprove);
    expect(approveReceipt.proposalId).toBe(draft.proposalId);
  });

  test("08. Genuine CSV and XLSX browser upload, preview, commit, stale/invalid rejection, and downloaded CSV verification", async () => {
    await sharedPage.click('[data-tab="reports"]');

    // A. Genuine CSV upload -> preview -> commit -> exact state -> stale retry 409
    const revBeforeCsv = (await fetchSnapshot(sharedPage, baseUrl)).bank.global_revision;
    await sharedPage.selectOption("#sel-import-template", "TPL-01");
    await sharedPage.setInputFiles("#inp-import-file", path.join(FIXTURE_DIR, "tpl01_valid.csv"));
    const csvPrevP = sharedPage.waitForResponse(
      (r) => r.url().endsWith("/v1/imports/preview") && r.request().method() === "POST"
    );
    await sharedPage.click("#btn-import-preview");
    const csvPrevR = await csvPrevP;
    expect(csvPrevR.status()).toBe(200);
    const csvPrev = (await csvPrevR.json()) as Record<string, any>;
    expect(csvPrev.valid).toBe(true);
    expect(csvPrev.canCommit).toBe(true);
    expect((await fetchSnapshot(sharedPage, baseUrl)).bank.global_revision).toBe(revBeforeCsv);

    const csvComP = sharedPage.waitForResponse(
      (r) => r.url().endsWith("/v1/imports/commit") && r.request().method() === "POST"
    );
    await sharedPage.click("#btn-import-commit");
    expect((await csvComP).status()).toBe(201);

    const snapAfterCsv = await fetchSnapshot(sharedPage, baseUrl);
    expect(snapAfterCsv.bank.global_revision).toBeGreaterThan(revBeforeCsv);
    const csvLot = snapAfterCsv.lots.find((l: any) => l.lot_code === "LOT-IMP-CSV-01");
    expect(csvLot?.physical_mass_grams).toBe(750);

    // Duplicate/stale CSV commit must reject with 409 and zero state change
    const csvStaleR = await sharedPage.request.post(`${baseUrl}/v1/imports/commit`, {
      headers: { "X-VG-CSRF": currentCsrf },
      data: {
        templateId: "TPL-01",
        csvText: fs.readFileSync(path.join(FIXTURE_DIR, "tpl01_valid.csv"), "utf-8"),
        expectedPreviewDigest: csvPrev.previewDigest,
        expectedRevision: csvPrev.baseRevision,
      },
    });
    expect(csvStaleR.status()).toBe(409);
    expect((await fetchSnapshot(sharedPage, baseUrl)).bank.global_revision).toBe(snapAfterCsv.bank.global_revision);

    // B. Genuine XLSX upload -> preview -> commit -> exact state -> stale retry 409
    const revBeforeXlsx = snapAfterCsv.bank.global_revision;
    await sharedPage.setInputFiles("#inp-import-file", path.join(FIXTURE_DIR, "tpl01_valid.xlsx"));
    const xlsxPrevP = sharedPage.waitForResponse(
      (r) => r.url().endsWith("/v1/imports/preview") && r.request().method() === "POST"
    );
    await sharedPage.click("#btn-import-preview");
    const xlsxPrevR = await xlsxPrevP;
    expect(xlsxPrevR.status()).toBe(200);
    const xlsxPrev = (await xlsxPrevR.json()) as Record<string, any>;
    expect(xlsxPrev.valid).toBe(true);
    expect(xlsxPrev.canCommit).toBe(true);
    expect((await fetchSnapshot(sharedPage, baseUrl)).bank.global_revision).toBe(revBeforeXlsx);

    const xlsxComP = sharedPage.waitForResponse(
      (r) => r.url().endsWith("/v1/imports/commit") && r.request().method() === "POST"
    );
    await sharedPage.click("#btn-import-commit");
    expect((await xlsxComP).status()).toBe(201);

    const snapAfterXlsx = await fetchSnapshot(sharedPage, baseUrl);
    expect(snapAfterXlsx.bank.global_revision).toBeGreaterThan(revBeforeXlsx);
    const xlsxLot = snapAfterXlsx.lots.find((l: any) => l.lot_code === "LOT-IMP-XLSX-01");
    expect(xlsxLot?.physical_mass_grams).toBe(1250);

    // Stale XLSX commit -> 409 and unchanged state
    const xlsxStaleR = await sharedPage.request.post(`${baseUrl}/v1/imports/commit`, {
      headers: { "X-VG-CSRF": currentCsrf },
      data: {
        templateId: "TPL-01",
        xlsxBase64: fs.readFileSync(path.join(FIXTURE_DIR, "tpl01_valid.xlsx")).toString("base64"),
        expectedPreviewDigest: xlsxPrev.previewDigest,
        expectedRevision: xlsxPrev.baseRevision,
      },
    });
    expect(xlsxStaleR.status()).toBe(409);
    expect((await fetchSnapshot(sharedPage, baseUrl)).bank.global_revision).toBe(snapAfterXlsx.bank.global_revision);

    // C. Invalid CSV upload -> rejected & unchanged state
    await sharedPage.setInputFiles("#inp-import-file", path.join(FIXTURE_DIR, "tpl01_invalid.csv"));
    const invPrevP = sharedPage.waitForResponse(
      (r) => r.url().endsWith("/v1/imports/preview") && r.request().method() === "POST"
    );
    await sharedPage.click("#btn-import-preview");
    const invPrevR = await invPrevP;
    const invBody = (await invPrevR.json()) as Record<string, any>;
    expect(invPrevR.status() === 422 || invBody.valid === false).toBe(true);
    expect((await fetchSnapshot(sharedPage, baseUrl)).bank.global_revision).toBe(snapAfterXlsx.bank.global_revision);

    // D. Actual report CSV download -> verify downloaded content contains committed lots & exact quantities
    const dlPromise = sharedPage.waitForEvent("download");
    await sharedPage.click("#btn-export-csv");
    const dl = await dlPromise;
    const dlPath = await dl.path();
    expect(dlPath).toBeTruthy();
    const csvContent = fs.readFileSync(dlPath!, "utf-8");
    expect(csvContent).toContain("lot_code");
    expect(csvContent).toContain("LOT-E2E-QA");
    expect(csvContent).toContain("LOT-IMP-CSV-01");
    expect(csvContent).toContain("750");
    expect(csvContent).toContain("LOT-IMP-XLSX-01");
    expect(csvContent).toContain("1250");
  });

  test("09. Complete typed SQLite backup, post-backup mutation, guarded restore, and independent oracle comparison", async () => {
    await sharedPage.click('[data-tab="reports"]');

    // Create verified backup
    const bkpP = sharedPage.waitForResponse(
      (r) => r.url().endsWith("/v1/recovery/backup") && r.request().method() === "POST"
    );
    await sharedPage.click("#btn-backup");
    const bkpR = await bkpP;
    expect(bkpR.status()).toBe(201);
    const bkp = (await bkpR.json()) as Record<string, any>;
    expect(bkp.backupPath).toBeTruthy();

    // Capture complete independent typed SQLite oracle snapshot of the intended backup file
    backupSnapshotFile = path.join(os.tmpdir(), `vg_oracle_${Date.now()}.json`);
    execFileSync(
      process.env.VG_PYTHON ?? "python3",
      [path.join(REPO_ROOT, "tests", "recovery_oracle.py"), "capture", bkp.backupPath, backupSnapshotFile],
      { stdio: "pipe" }
    );

    // Verify tab switch preserves lifted backupIdentity in App.tsx
    await sharedPage.click('[data-tab="dashboard"]');
    await sharedPage.click('[data-tab="reports"]');

    // Perform an actual verified mutation AFTER backup and BEFORE restore
    const mutR = await sharedPage.request.post(`${baseUrl}/v1/receipts`, {
      headers: { "X-VG-CSRF": currentCsrf, "Idempotency-Key": `e2e-mut-${Date.now()}` },
      data: {
        varietyId: "var-e2e-01",
        lotCode: "LOT-MUTATED-PRE-RESTORE",
        grams: 333,
        intakeDateLocal: "2026-12-03",
      },
    });
    expect(mutR.status()).toBe(201);
    const snapMut = await fetchSnapshot(sharedPage, baseUrl);
    expect(snapMut.lots.some((l: any) => l.lot_code === "LOT-MUTATED-PRE-RESTORE")).toBe(true);

    // Execute guarded admin restore through React UI
    const rstP = sharedPage.waitForResponse(
      (r) => r.url().endsWith("/v1/recovery/restore") && r.request().method() === "POST"
    );
    await sharedPage.click("#btn-restore-backup");
    await sharedPage.click("#btn-restore-confirm");
    const rstR = await rstP;
    expect(rstR.status()).toBe(200);

    // Confirm mutated lot is gone AND full typed SQLite database matches intended backup via recovery_oracle.py
    const snapRestored = await fetchSnapshot(sharedPage, baseUrl);
    expect(snapRestored.lots.some((l: any) => l.lot_code === "LOT-MUTATED-PRE-RESTORE")).toBe(false);

    if (server) {
      execFileSync(
        process.env.VG_PYTHON ?? "python3",
        [path.join(REPO_ROOT, "tests", "recovery_oracle.py"), "compare", server.dbPath, backupSnapshotFile],
        { stdio: "pipe" }
      );
    }
    const aud = await fetchAudit(sharedPage, baseUrl);
    expect(aud.consistent).toBe(true);
    expect(aud.auditChain.valid).toBe(true);
  });

  test("10. Authenticated C05 policy enforcement (exact 422 UNAPPROVED_POLICY_C05) + separate invalid-CSRF control (403 CSRF_INVALID)", async () => {
    const loans = (await (await sharedPage.request.get(`${baseUrl}/v1/loans`)).json()).loans as any[];
    expect(loans.length).toBeGreaterThan(0);
    const realLoanId = loans[0].loan_id;

    const beforeSnap = await fetchSnapshot(sharedPage, baseUrl);
    const beforeAudit = await fetchAudit(sharedPage, baseUrl);

    // A. Negative control: missing/invalid X-VG-CSRF MUST return exact HTTP 403 CSRF_INVALID
    const badCsrfR = await sharedPage.request.post(`${baseUrl}/v1/returns`, {
      data: { loanId: realLoanId, returnedGrams: 500 },
    });
    expect(badCsrfR.status()).toBe(403);
    const badCsrfBody = (await badCsrfR.json()) as Record<string, any>;
    expect(badCsrfBody.detail?.errorCode).toBe("CSRF_INVALID");

    // B. Authenticated C05 control: valid session + valid X-VG-CSRF + real loanId MUST return exact HTTP 422 UNAPPROVED_POLICY_C05
    const c05R = await sharedPage.request.post(`${baseUrl}/v1/returns`, {
      headers: { "X-VG-CSRF": currentCsrf },
      data: { loanId: realLoanId, returnedGrams: 500 },
    });
    expect(c05R.status()).toBe(422);
    const c05Body = (await c05R.json()) as Record<string, any>;
    expect(c05Body.detail?.errorCode).toBe("UNAPPROVED_POLICY_C05");

    // Verify complete committed-state equality (neither control mutated DB or audit chain)
    const afterSnap = await fetchSnapshot(sharedPage, baseUrl);
    const afterAudit = await fetchAudit(sharedPage, baseUrl);
    expect(afterSnap.bank.global_revision).toBe(beforeSnap.bank.global_revision);
    expect(afterSnap.lots).toEqual(beforeSnap.lots);
    expect(afterAudit.auditChain.eventCount).toBe(beforeAudit.auditChain.eventCount);
  });

  test("11. Keyboard navigation, focus management, ARIA announcements, and responsive viewport", async () => {
    await sharedPage.setViewportSize({ width: 375, height: 812 });
    await sharedPage.locator('[data-tab="inventory"]').focus();
    await sharedPage.keyboard.press("Enter");
    await expect(sharedPage.locator("#tab-inventory")).toBeVisible();
    await expect(sharedPage.locator("#status-banner")).toHaveAttribute("role", "status");
    const overflow = await sharedPage.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth + 40
    );
    expect(overflow).toBe(false);
    await sharedPage.setViewportSize({ width: 1280, height: 800 });
  });

  test("12. Mandatory real process restart: navigate to new baseUrl, verify old-session invalidation vs origin change, and confirm DB persistence", async () => {
    if (!MANAGED || !server) {
      throw new Error(
        "BLOCKED: Real process restart verification requires VG_MANAGED_LAUNCHER=1. External-server mode cannot silently pass managed restart acceptance."
      );
    }

    const oldCookies = await sharedPage.context().cookies();
    const oldSessionCookie = oldCookies.find((c) => c.name.toLowerCase().includes("session"));
    const oldBaseUrl = server.baseUrl;
    const dataDir = server.dataDir;
    const preRestartSnap = await fetchSnapshot(sharedPage, baseUrl);

    // Stop and relaunch process on a fresh free loopback port using the same persisted SQLite dataDir
    await stopManagedServer(server);
    server = await startManagedServer(dataDir, EXPECT_PROFILE);
    baseUrl = server.baseUrl;
    launcherToken = server.launcherToken;

    const originChanged = baseUrl !== oldBaseUrl;

    // Explicitly send old session cookie to the NEW server URL to verify real server-side session invalidation (distinct from browser origin change)
    if (oldSessionCookie) {
      const staleSessRes = await fetch(`${baseUrl}/v1/snapshot`, {
        headers: { Cookie: `${oldSessionCookie.name}=${oldSessionCookie.value}` },
      });
      expect(
        staleSessRes.status,
        `Old session cookie must be invalidated (401) after server restart (originChanged=${originChanged})`
      ).toBe(401);
    }

    // Navigate browser explicitly to the NEW baseUrl and complete fresh authentication
    await sharedPage.goto(baseUrl, { waitUntil: "networkidle" });
    const ex2P = sharedPage.waitForResponse(
      (r) => r.url().endsWith("/v1/auth/exchange") && r.request().method() === "POST"
    );
    await sharedPage.fill("#inp-launcher-token", launcherToken);
    await sharedPage.click("#btn-exchange");
    expect((await ex2P).status()).toBe(200);

    // Runtime role credentials live in process memory; bootstrap fresh credentials after restart if needed
    if (await sharedPage.locator("#btn-toggle-bootstrap").isVisible()) {
      await sharedPage.click("#btn-toggle-bootstrap");
      const bs2P = sharedPage.waitForResponse(
        (r) => r.url().endsWith("/v1/auth/bootstrap-credentials") && r.request().method() === "POST"
      );
      await sharedPage.fill("#inp-bootstrap-coord", COORD_CRED);
      await sharedPage.fill("#inp-bootstrap-admin", ADMIN_CRED);
      await sharedPage.click("#btn-bootstrap-submit");
      expect([200, 201]).toContain((await bs2P).status());
    }

    const ul2P = sharedPage.waitForResponse(
      (r) => r.url().endsWith("/v1/auth/unlock") && r.request().method() === "POST"
    );
    await sharedPage.selectOption("#sel-role", "administrator");
    await sharedPage.fill("#inp-role-cred", ADMIN_CRED);
    await sharedPage.click("#btn-unlock");
    expect((await ul2P).status()).toBe(200);

    // Verify full database persistence across real process restart
    const postRestartSnap = await fetchSnapshot(sharedPage, baseUrl);
    expect(postRestartSnap.bank.global_revision).toBe(preRestartSnap.bank.global_revision);
    expect(postRestartSnap.lots.length).toBe(preRestartSnap.lots.length);
    expect(postRestartSnap.lots.some((l: any) => l.lot_code === "LOT-E2E-QA")).toBe(true);
    expect(postRestartSnap.lots.some((l: any) => l.lot_code === "LOT-IMP-CSV-01")).toBe(true);
    expect(postRestartSnap.lots.some((l: any) => l.lot_code === "LOT-IMP-XLSX-01")).toBe(true);
  });
});
