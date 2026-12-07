# VithaiGuard Demo Video Script (about 3 minutes)

**Record with:** Cmd + Shift + 5 on the Mac (select "Record Selected Portion", include the microphone if you narrate).
**Use the profile that shows every feature:** `m1-nonpacket-demo` (the shortage simulation is enabled there).

## Before recording

```bash
cd ~/VithaiGuard/app && source ~/vg_venv_up/bin/activate
rm -rf ~/vithaiguard_demo_data
python3 launcher/start_local.py --demo-profile m1-nonpacket-demo --port 8765 --data-dir ~/vithaiguard_demo_data
```

1. Open the address the launcher prints. Paste the launcher token and click **Exchange Token**.
2. Click **Initial Setup (Bootstrap Credentials)**, set a coordinator PIN (8+ characters) and an admin passphrase (12+ characters), and save.
3. Unlock **Coordinator**.
4. Make the browser window about 1440 × 900, close other tabs, and hide desktop notifications.
5. Rehearse once without recording.

## Shots and narration

| Time | On screen (clicks) | Say (simple English; a Tamil version is fine too) |
|---|---|---|
| 0:00–0:20 | Dashboard, full view | "Community seed banks keep traditional varieties alive by lending seed to farmers. When seed is short, coordinators must decide who gets how much, often from a notebook. VithaiGuard helps with that decision, offline and in Tamil." |
| 0:20–0:40 | Point at the four cards: Usable Seed, Reserve Stock, Open Demand, Shortfall | "It keeps an exact ledger in whole grams. Here: usable seed, the conservation reserve that is never lent out, open requests, and the shortfall if we shared today's stock." |
| 0:40–1:00 | Click **தமிழ்**, pause, click **English** | "Every screen works in Tamil. It runs on one laptop with no internet, no cloud account and no cost." |
| 1:00–1:35 | **Planning & Conservation** → choose the variety → **Run Astra M1 Shortage Preview**; then **Dashboard** | "It simulates many possible seasons, with returns, losses and demand, and reports the chance of a shortage with a confidence interval. Back on the dashboard, the forecast and scenario panels now show this run." |
| 1:35–2:20 | **Distribution & Loans** → **Run Astra M2 Allocation Draft** → scroll to the explanation → **Approve & Issue Allocation** | "When requests exceed supply, it proposes a fair split. Every request gets the same share met, here two-thirds, and the reserve stays protected. It explains why, and nothing is issued until the coordinator approves." |
| 2:20–2:40 | **Reports & System** → **Verify Audit & Ledger** | "Every change goes into a tamper-evident audit log that can be checked at any time." |
| 2:40–3:00 | Back to the Dashboard | "VithaiGuard is an open-source prototype tested on synthetic data. Next, we will test it with a real seed bank and a Tamil agronomy review. Thank you." |

## Honesty checklist (keep the video truthful)

- The amber "SYNTHETIC CANDIDATE ONLY" banner must stay visible; say the data is synthetic.
- Do not say it is used by a real seed bank, or show numbers as real results.
- If you mention testing, say "18 test suites and 24 browser tests pass on my laptop".

## After recording

- Trim the start and end in QuickTime (Edit → Trim) and export at 1080p.
- Keep the file outside the Git repository (videos are large); upload it where the organiser asks.
- Stop the app with Ctrl + C.
