/** Seed care in the real app: a damp and fading lot is caught, a variety card is saved, and a salty field finds its seed. */
import { test, expect } from "@playwright/test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { startManagedServer, stopManagedServer } from "./managedLauncher.mjs";

const REPO_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const ADMIN = "care-admin-pass-2026";

test("14. Storage check, variety card and field match, using only the screens", async ({ page }) => {
  const dataDir = fs.mkdtempSync(path.join(os.tmpdir(), "vg-care-"));
  const server = (await startManagedServer({
    repoRoot: REPO_ROOT,
    dataDir,
    profile: process.env.VG_EXPECT_PROFILE ?? "default",
    pythonBin: process.env.VG_PYTHON ?? "python3",
  })) as any;
  const status = page.locator("#status-banner");
  try {
    await page.goto(`${server.baseUrl}/#start=${server.launcherToken}`);
    await page.fill("#inp-bootstrap-coord", "care-coord-2026");
    await page.fill("#inp-bootstrap-admin", ADMIN);
    await page.click("#btn-bootstrap-submit");
    await expect(page.locator("#form-bootstrap-credentials")).toHaveCount(0);

    // Someone who may only view can read the screen but cannot save a card.
    await page.click('[data-tab="care"]');
    await expect(page.locator("#tbl-storage tbody tr").first()).toBeVisible();
    await expect(page.locator("#btn-save-card")).toBeDisabled();
    await page.selectOption("#sel-role", "administrator");
    await page.fill("#inp-role-cred", ADMIN);
    await page.click("#btn-unlock");
    await expect(page.locator("#role-badge")).toContainText("administrator");

    await page.click('[data-tab="inventory"]');
    await page.fill("#inp-rcpt-lot-code", "CARE-1");
    await page.fill("#inp-rcpt-grams", "5000");
    await page.fill("#inp-rcpt-date", "2026-08-01");
    await page.click("#btn-record-receipt");
    await expect(status).toHaveText("Seed receipt saved.");
    const snap = await (await page.request.get(`${server.baseUrl}/v1/snapshot`)).json();
    await page.selectOption("#sel-qt-lot", snap.lots.find((l: any) => l.lot_code === "CARE-1").lot_id);
    await page.fill("#inp-qt-sample-grams", "0");
    for (const [day, sprouted, moisture] of [["2026-09-01", "95", ""], ["2026-12-01", "80", "14.5"]]) {
      await page.fill("#inp-qt-date", day);
      await page.fill("#inp-qt-germ", sprouted);
      await page.fill("#inp-qt-moisture", moisture);
      await page.click("#btn-submit-test");
      await expect(page.locator("#tab-inventory")).toContainText(`${sprouted}% sprouted`);
      await expect(page.locator("#tab-inventory .result").last()).toContainText(`${sprouted}% sprouted`);
      await expect(page.locator("#inp-qt-moisture")).toHaveValue("");
    }

    await page.click('[data-tab="care"]');
    const row = page.locator("#tbl-storage tr", { hasText: "CARE-1" });
    await expect(row).toContainText("80%");
    await expect(row).toContainText("before: 95%");
    await expect(row).toContainText("Sprouting is falling");
    await expect(row).toContainText("Too damp to store");

    // No card yet: the search says so and does not guess.
    await page.check("#chk-field-SALT");
    await page.click("#btn-field-match");
    await expect(page.locator("#tab-care")).toContainText("No saved card fits this field.");

    await page.selectOption("#sel-card-SALT", "PUBLISHED");
    await page.fill("#inp-card-code", "Murugan");
    await page.fill("#inp-card-source", "Test source");
    await page.click("#btn-save-card");
    await expect(status).toContainText("Use a farmer code with a number");
    await page.fill("#inp-card-code", "FARMER-12");
    await page.click("#btn-save-card");
    await expect(status).toHaveText("Variety card saved.");
    await expect(page.locator("#form-variety-card")).toContainText("3 of 7 details saved");

    await page.click("#btn-field-match");
    await expect(page.locator("#tab-care")).toContainText("Varieties found: 1");
    await expect(page.locator("#tab-care")).toContainText("Salty soil or water: Published source");
    const csv = await (await page.request.get(`${server.baseUrl}/v1/exports/variety-cards.csv`)).text();
    expect(csv).not.toContain("FARMER-12"); // the farmer has not agreed to sharing

    // The card is still there after a reload, and the screen works in Tamil on a phone-sized window.
    await page.click("#lang-toggle");
    await page.reload();
    await page.click('[data-tab="care"]');
    await expect(page.locator("#inp-card-code")).toHaveValue("FARMER-12");
    await expect(page.locator("#tab-care")).toContainText("முளைப்பு குறைந்து வருகிறது");
    await page.setViewportSize({ width: 390, height: 800 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    const audit = await (await page.request.get(`${server.baseUrl}/v1/audit/verify`)).json();
    expect(audit.consistent).toBe(true);
  } finally {
    await stopManagedServer(server);
    fs.rmSync(dataDir, { recursive: true, force: true });
  }
});
