/**
 * A coordinator's whole day with a variety the bank has never held before, in the real app:
 * sign in from the launcher link, add the variety, receive seed, fail and pass a germination test,
 * set the reserve, share the seed, close the partly filled request and share again.
 */
import { test, expect, type Page } from "@playwright/test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { startManagedServer, stopManagedServer } from "./managedLauncher.mjs";

const REPO_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const ADMIN = "workflow-admin-pass-2026";

async function snapshot(page: Page, baseUrl: string) {
  return (await (await page.request.get(`${baseUrl}/v1/snapshot`)).json()) as Record<string, any>;
}

test("13. New variety from first receipt to a second round of sharing, using only the screens", async ({ page }) => {
  const dataDir = fs.mkdtempSync(path.join(os.tmpdir(), "vg-workflow-"));
  const server = (await startManagedServer({
    repoRoot: REPO_ROOT,
    dataDir,
    profile: process.env.VG_EXPECT_PROFILE ?? "default",
    pythonBin: process.env.VG_PYTHON ?? "python3",
  })) as any;
  const status = page.locator("#status-banner");
  const lot = async () => (await snapshot(page, server.baseUrl)).lots.find((l: any) => l.lot_code === "MS-2026-01");
  try {
    // The launcher link signs in to view, removes the one-time code from the address bar and offers first-time setup.
    await page.goto(`${server.baseUrl}/#start=${server.launcherToken}`);
    await page.fill("#inp-bootstrap-coord", "workflow-coord-2026");
    expect(page.url()).not.toContain(server.launcherToken);
    await page.fill("#inp-bootstrap-admin", ADMIN);
    await page.click("#btn-bootstrap-submit");
    await expect(page.locator("#form-bootstrap-credentials")).toHaveCount(0);
    await page.selectOption("#sel-role", "administrator");
    await page.fill("#inp-role-cred", "wrong-passphrase");
    await page.click("#btn-unlock");
    await expect(status).toHaveText("Wrong PIN or passphrase for this role.");
    await page.fill("#inp-role-cred", ADMIN);
    await page.click("#btn-unlock");
    await expect(page.locator("#role-badge")).toContainText("administrator");

    await page.click('[data-tab="inventory"]');
    await page.click("details.fold > summary");
    await page.fill("#inp-var-code", "MS");
    await page.fill("#inp-var-name-en", "Mappillai Samba");
    await page.fill("#inp-var-name-ta", "மாப்பிள்ளை சம்பா");
    await page.click("#btn-create-variety");
    await expect(status).toHaveText("Variety added.");

    await page.selectOption("#inp-rcpt-variety", "var-ms");
    await page.fill("#inp-rcpt-lot-code", "MS-2026-01");
    await page.fill("#inp-rcpt-grams", "10000");
    await page.fill("#inp-rcpt-date", "2026-11-20");
    await page.click("#btn-record-receipt");
    await expect(status).toHaveText("Seed receipt saved.");
    // The same code again is refused in plain words.
    await page.fill("#inp-rcpt-lot-code", "MS-2026-01");
    await page.click("#btn-record-receipt");
    await expect(status).toHaveText("This lot code is already used. Choose another one.");

    await page.selectOption("#sel-qt-lot", (await lot()).lot_id);
    await page.fill("#inp-qt-sample-grams", "0");
    await page.fill("#inp-qt-germ", "40");
    await page.click("#btn-submit-test");
    await expect(page.locator("#tab-inventory")).toContainText("This lot stays on hold. At least 75% must sprout");
    expect(await lot()).toMatchObject({ quality_test_status: "FAILED", distribution_eligibility: "QUARANTINED", eligible_unreserved_grams: 0 });
    await page.fill("#inp-qt-germ", "90");
    await page.click("#btn-submit-test");
    await expect(page.locator("#tab-inventory")).toContainText("This lot can now be given out.");
    expect((await lot()).eligible_unreserved_grams).toBe(10000);

    await page.click('[data-tab="distribution"]');
    await page.locator("#form-request select").selectOption("var-ms");
    await expect(page.locator("#btn-draft-m2")).toBeDisabled();
    for (const [group, grams] of [["GROUP-A", "8000"], ["GROUP-B", "8000"]]) {
      await page.fill("#inp-req-group", group);
      await page.fill("#inp-req-grams", grams);
      await page.click("#btn-register-request");
      await expect(page.locator("#tab-distribution table").first()).toContainText(group);
    }
    await page.click("#btn-draft-m2");
    await expect(status).toContainText("No reserve is set for this variety");

    await page.click('[data-tab="planning"]');
    await page.selectOption("#sel-reserve-variety", "var-ms");
    await page.fill("#inp-reserve-grams", "2000");
    await page.click("#btn-save-reserve");
    await expect(status).toContainText("Reserve saved");
    await page.click("#btn-preview-m3-reserve");
    await expect(page.locator("#tab-planning")).toContainText("2,000 g is protected in the reserve");

    await page.click('[data-tab="distribution"]');
    await page.locator("#form-request select").selectOption("var-ms");
    await page.click("#btn-draft-m2");
    await expect(page.locator("#btn-approve-m2")).toHaveText("Approve and issue 8,000 g");
    // The farmers' sheet is printable in both languages and says it is not yet approved.
    const sheet = page.locator(".share-sheet");
    await expect(sheet).toBeHidden();
    await page.evaluate(() => { window.print = () => {}; });
    await page.click("#btn-print-share-sheet");
    await page.emulateMedia({ media: "print" });
    await expect(sheet).toBeVisible();
    await expect(sheet).toContainText("GROUP-A");
    await expect(sheet).toContainText("Suggestion only, not yet approved");
    await expect(sheet).toContainText("விதைப் பகிர்வுத் தாள்");
    await expect(page.locator("#btn-approve-m2")).toBeHidden();
    await page.emulateMedia({ media: "screen" });
    await page.evaluate(() => window.dispatchEvent(new Event("afterprint")));
    await page.click("#btn-approve-m2");
    await expect(sheet).toContainText("Approved by the coordinator");
    await expect(page.locator("#tab-distribution")).toContainText("8,000 g issued as 2 loan(s)");
    expect((await lot()).physical_mass_grams).toBe(2000);

    // Both farmers got half. Closing the two requests opens the next round.
    for (const group of ["GROUP-A", "GROUP-B"]) {
      const row = page.locator("tr", { hasText: group }).filter({ has: page.getByRole("button", { name: "Close" }) });
      await row.getByRole("button", { name: "Close" }).click();
      await expect(row).toHaveCount(0);
    }
    await page.fill("#inp-req-group", "GROUP-C");
    await page.fill("#inp-req-grams", "500");
    await page.click("#btn-register-request");
    await expect(page.locator("#tab-distribution table").first()).toContainText("GROUP-C");
    await page.click("#btn-draft-m2");
    await expect(page.locator("#tab-distribution")).toContainText("Give out 0 g of 500 g asked for");

    // Refusals are shown in Tamil too, and the language choice survives a reload.
    await page.click("#lang-toggle");
    await page.click("#btn-approve-m2");
    await expect(status).toContainText("வழங்க விதை இல்லை");
    await page.reload();
    await expect(page.locator("#lang-toggle")).toHaveText("English");
    const audit = await (await page.request.get(`${server.baseUrl}/v1/audit/verify`)).json();
    expect(audit.consistent).toBe(true);
  } finally {
    await stopManagedServer(server);
    fs.rmSync(dataDir, { recursive: true, force: true });
  }
});
