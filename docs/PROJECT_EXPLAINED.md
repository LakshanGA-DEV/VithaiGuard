# VithaiGuard, explained from start to finish

This document explains the whole project in plain language: the problem, the idea, how the software is built, the mathematics behind each decision, how it is kept safe, how it is tested, and what is still unfinished. It follows one order throughout: **intuition first, then why it exists, then how it works inside, then a worked example, then the maths, then where it lives in the code.**

Version described: **v0.9.4** (26 December 2026). Status: research prototype on synthetic data, for demonstration only.

---

## 1. The problem in one story

A village seed bank stores traditional paddy varieties. In June, twelve farmers ask for seed of one variety. The shelf holds 4.8 kg, but:

- 0.6 kg is from a lot that failed its germination test, so it must not be given out;
- 2 kg must never leave, because if a bad season wipes out the crop, that reserve is the only way the variety survives;
- three farmers from last year still owe seed back, but promised seed is not seed in the store;
- the farmers together asked for 3 kg.

The coordinator has to answer four questions, usually from a notebook:

1. **What do we really have?** (physical vs. eligible vs. reserved stock)
2. **What are we owed, and when?** (loans and returns)
3. **Will we run short next season or the one after?** (uncertainty)
4. **If there is not enough, who gets how much, fairly, without touching the reserve?** (allocation)

VithaiGuard is a small, offline, Tamil/English program that answers these four questions exactly and explains its answers. The coordinator still makes the decision.

## 2. Design principles (and why each one exists)

| Principle | Why |
|---|---|
| **Offline, one laptop** | Village seed banks often have unreliable internet and no IT budget. No cloud means no recurring cost and no data leaving the village. |
| **Tamil first** | The coordinators work in Tamil. A tool in English only would not be used. |
| **Integer grams** | `0.1 + 0.2 != 0.3` in floating point. Seed accounting must balance exactly, so every mass is a whole number of grams. |
| **Physical ≠ promised** | Counting a loan that has not been repaid as stock is the most common way a seed bank fools itself. Expected returns never enter the physical balance. |
| **Human approval** | Software can be wrong and communities need accountability. The system proposes; a coordinator confirms. |
| **Explain every number** | A fair rule nobody understands does not feel fair. Each allocation comes with its reasons. |
| **Tamper-evident history** | If records can be changed silently, trust disappears. Every change goes into a hash-chained audit log. |

## 3. Architecture

```
Browser (React + TypeScript, or the no-build fallback UI)
        │  same-origin HTTP on 127.0.0.1 only
        ▼
FastAPI backend (app/backend)          ← security, validation, transactions
        │
        ├── SQLite ledger              ← 20 tables, 128 triggers, integer grams,
        │                                 hash-chained audit_events
        └── Integration Bridge v0.4    ← converts ledger state into engine inputs
                │
                ▼
          Astra reference engine 1.0.0-review (M1–M4 mathematics)
```

**Why this shape?** The mathematics lives in its own engine with its own tests and a byte-for-byte manifest, so it cannot change by accident when the web app changes. The bridge is the only place that translates between "rows in a database" and "numbers for the maths". The backend owns safety rules and transactions. The UI only displays and collects input.

### 3.1 Main parts of the repository

| Folder | What it contains |
|---|---|
| `app/backend/app.py` | The FastAPI application: 47 HTTP routes, the security middleware, and transaction handling |
| `app/backend/security.py` | Launcher token, sessions, CSRF, credentials (PBKDF2), lockout, security headers |
| `app/backend/domain_integrity.py` | Ledger consistency checks and audit-chain verification |
| `app/backend/recovery.py` | Backups, verified restore, logical fingerprints of a database |
| `app/backend/import_export.py` | CSV and XLSX templates |
| `app/backend/seed_care.py` | Storage check, seed for a difficult field, and variety cards |
| `app/engine/bridge_v04/` | The bridge, the Astra engine (`upstream/astra/`), the database schema (`upstream/neon/PROVISIONAL_DATABASE_SCHEMA.sql`) and 64 engine tests |
| `app/frontend/src/` | React interface: Dashboard, Inventory, Distribution, Planning, Seed Care & Knowledge, Reports |
| `app/frontend/static_fallback/` | Plain HTML/JS interface used when the React build is missing. It does not have the Seed Care & Knowledge screen |
| `app/launcher/start_local.py` | One command to start everything with a demo profile |
| `app/localization/` | `en.json` and `ta.json`, plus a validator that checks both have the same keys |
| `app/tests/` | Python suites and the Playwright browser acceptance suite (14 tests × 2 demo profiles) |

### 3.2 The data model in brief

The ledger has 20 tables. The important ones:

- `seed_varieties`, `seed_lots`: what is stored, and in which physical batch.
- `quality_tests`: germination tests; a lot is **eligible** only with a current passing test.
- `stock_movements`: every gram that enters or leaves, as a signed integer (`delta_grams`). The physical balance of a lot is simply the sum of its movements.
- `reserve_policies`: the conservation floor per variety and season.
- `seed_requests`, `proposals`, `coordinator_approvals`, `loan_issues`, `return_receipts`: the path from "a farmer asks" to "seed is issued" to "seed comes back".
- `audit_events`: the hash-chained history.

One more table, `variety_cards`, is made the first time a card is saved. Its rows can be added but never changed or deleted.

Triggers in the schema refuse impossible writes. For example, `issue_capacity_guard` aborts a loan issue that would take more than the lot's eligible stock or dip into the reserve.

## 4. The four mathematical modules

The exact rules are in `app/engine/bridge_v04/upstream/astra/MATHEMATICAL_CONTRACTS.md`. This section explains them.

### M1: Will we run short? (seasonal shortage simulation)

**Intuition.** We cannot know next season's demand, returns or storage losses, but we can describe a few plausible "states of the world" with probabilities, play many possible futures, and count how often we run short.

**How it works.** For each simulated path and each season:

1. Draw a state (for example, "good year", "bad year") from the declared probabilities.
2. Lose `L = floor(E × lossFraction)` grams of eligible stock to storage loss.
3. Loans that fall due return `B = floor(outstanding × returnFraction)` grams, of which `A = floor(B × acceptedFraction)` pass quality and become eligible; the rest is held.
4. Issue `X = min(D, available − reserve)` to meet demand `D`, never touching the reserve.
5. Record a shortage if `D > X`.

Physical stock always balances exactly: `S′ = S − L + B + H − W − X`.

**Reporting uncertainty honestly: the Wilson interval.** If 30 of 200 simulated paths have at least one shortage, the estimate is `p = 0.15`. But 200 paths is a finite sample, so the engine also reports a 95% Wilson score interval:

```
center = (p + z²/2n) / (1 + z²/n)
half   = z · sqrt( p(1−p)/n + z²/4n² ) / (1 + z²/n)        z = 1.96
```

For `p = 0.15, n = 200` this gives **[0.107, 0.206]**. Wilson is used instead of the simple `p ± 1.96·sqrt(p(1−p)/n)` because the simple version behaves badly near 0 and 1, which is exactly where "almost never short" or "almost always short" answers live. Results are reproducible: the same random seed and inputs always give the same output.

*Code:* `reference_engine/__init__.py` (the Wilson calculation is a few lines near the end of the M1 function).

### M2: Who gets how much? (fair allocation)

**Intuition.** When there is not enough seed, measure fairness by the **fraction of each request that is met**, not by raw grams. A farmer who asked for 100 g and received 100 g is fully served; a farmer who asked for 700 g and received 100 g is not.

**Mode 1, proportional (largest remainder).** Used when there are no minimums or packet sizes. Give everyone the same fraction, rounded down to whole grams, then hand out the leftover grams one by one to the largest remainders.

*Worked example:* 1,000 g available; requests of 700, 400 and 100 g (1,200 g in total).

| Request | Exact share 1000·d/1200 | Floor | Remainder | Final |
|---|---|---|---|---|
| A (700 g) | 583.33 | 583 | 1/3 | **584** (wins the tie by request order) |
| B (400 g) | 333.33 | 333 | 1/3 | **333** |
| C (100 g) | 83.33 | 83 | 1/3 | **83** |
| Total | | 999 | 1 g left | **1,000** |

**Mode 2, exact discrete max-min.** Used when seed must be issued in packets or with minimum amounts. Goal: make the *worst-served* request's fraction as large as possible, then issue as much as possible in total, then break ties in the approved order. The engine binary-searches the target fraction `z` with exact fractions (no floating-point errors): for a candidate `z`, each request needs `ceil(z·dᵢ/u)` packets, and if the total fits, `z` is achievable.

*Worked example:* the same requests, but seed goes out in 100 g packets, so 10 packets are available and the requests are 7, 4 and 1 packets.

- Fully serving everyone would need 12 packets, which is too many.
- Target `z = 3/4`: A needs ceil(5.25) = 6, B needs 3, C needs ceil(0.75) = 1, total 10 packets. ✔
- Any higher target needs at least 11 packets.

Result: **A 600 g (86%), B 300 g (75%), C 100 g (100%)**. No other split of 10 packets gives a worst case better than 75%. If constraints cannot be met at all, the engine returns `INFEASIBLE` and says why, instead of silently breaking a rule.

*Verification:* `app/tests/test_v091_math_properties.py` compares the engine against brute force on random small cases (about 650 comparisons, all matching).

### M3: What must never leave? (conservation reserve)

**Intuition.** Treat the reserve like the last coins in a piggy bank that you never spend.

With eligible stock `E`, existing commitments `C` and reserve floor `R`:

```
free      = max(0, E − C)
protected = min(R, free)
surplus   = max(0, free − R)      ← the most that can be given out by choice
```

*Example:* `E = 5,000 g, C = 1,000 g, R = 2,000 g` gives `free = 4,000`, `protected = 2,000` and **surplus = 2,000 g**. A new request for 2,500 g can receive at most 2,000 g. M2 and M4 receive these net figures, so commitments are never subtracted twice.

### M4: What must be grown again? (regeneration shortlist)

**Intuition.** Seed slowly loses the ability to germinate. Before a variety's stock gets dangerously low, some of it must be planted to produce fresh seed.

**How it works.** Varieties with a current passing test at or below the low-stock cutoff are **URGENT**; others are **ROUTINE**; anything with missing, stale or failed tests goes to **REVIEW**, even if it is scarce, because planting seed that will not germinate wastes the season. Within the urgent tier, varieties are ordered by the shortest remaining planting window, then by whether a backup exists, then by local rarity. Every candidate must also pass season, sample-size, source-lot, reserve and plot-capacity checks.

## 5. Three problems beside sharing

These are separate from the four modules above and never change stock, reserves or loans.

**Seed dying in storage.** Every lot in stock is checked against the results already saved. The screen says when a lot was never tested, when its last test is or soon will be too old, when too few seeds sprout, when its best-before date has passed, and when paddy is too damp to keep. The moisture limit is 13%, or 8% in vapour-proof storage (Indian Minimum Seed Certification Standards, 2013). Other crops are shown without a limit, because none has been checked for them yet.

A fall in germination is only reported when it is larger than chance would usually explain. With 95 of 100 seeds sprouting before and 85 of 100 now, the pooled rate is 0.90, the spread is √(0.9 × 0.1 × (1/100 + 1/100)) = 0.042, and z = 0.10 / 0.042 = 2.36. That is above 1.645 (one-sided, 5% level), so it is reported. 95 to 92 gives z = 0.86 and is not. Only an earlier day and the same test method are compared.

**Choosing seed for a difficult field.** The coordinator ticks flood, drought, salt or pests. The app lists the varieties whose card says they stand up to it, with where that knowledge comes from (farmers, a printed source or a field trial) and how much can be shared above the reserve. A variety without a card is named as not checked. It is never guessed.

**Knowledge that is never written down.** A variety card holds a farmer code, the village, the crop time, how it is grown, its uses and the source. Every save makes a new version and an entry in the hash-chained history. Only cards a farmer agreed to share are in the download, and taking the agreement back removes the card from the next one. A card is a record for the seed bank, not a legal registration.

## 6. A request's journey through the system

1. A coordinator records requests (Distribution tab).
2. They open Planning, preview the reserve (M3) and generate an allocation proposal (M2). The UI shows why each farmer got what they got.
3. The coordinator checks the table and presses "Approve and issue". Nothing changes until they do. If a request was only partly filled, it is closed before that variety is shared again.
4. On approval, one database transaction writes loan issues, stock movements and audit events together. If anything fails, nothing is written.
5. If the same approval is sent twice (for example, a network retry), the idempotency records return the original result instead of issuing seed twice.
6. When seed comes back, a return receipt will credit only the accepted quantity. This step is built and tested separately, and stays locked until the repayment rule (C05) is approved.

## 7. Security, and why each control exists

| Threat | Control | Where |
|---|---|---|
| Someone on the same Wi-Fi opens the app | Server binds to `127.0.0.1` only; `Host` and `Origin` must be local | `security.py` `check_host_and_origin` |
| A malicious web page tricks the browser into sending requests | `SameSite=Strict` cookie plus an `X-VG-CSRF` header on every change | `security.py` `require_session` |
| Guessing the coordinator PIN | PBKDF2-SHA256 (100,000 iterations), constant-time comparison, 5-minute lockout after 10 failures | `security.py` `unlock_role` |
| **SQL injection** | All request data goes through `?` parameters. A test parses every backend file and fails if string-built SQL appears outside approved, validated table names. Table names from uploaded backups must match `^[A-Za-z_][A-Za-z0-9_]{0,63}$`. Runtime tests send `x'); DROP TABLE seed_lots; --` through the API and check it is stored as plain text | `tests/test_v092_security_hardening.py`, `recovery.py` `_safe_identifier` |
| Injected scripts, clickjacking, content sniffing | Content-Security-Policy `script-src 'self'`, `frame-ancestors 'none'`, `nosniff`, `X-Frame-Options: DENY` on every response | `security.py` `SECURITY_HEADERS` |
| Records edited after the fact | SHA-256 hash chain over `audit_events`; verification endpoint | `domain_integrity.py` `verify_audit_chain` |
| Leaking data to the internet | No external assets; the browser tests fail on any external request | Playwright suite |

Open items: role credentials are reset on every restart (S2), and backups are not encrypted (S5). Both are policy decisions for the project lead. The full review is in `docs/engineering/SECURITY_REVIEW.md`.

## 8. How correctness is checked

| Layer | What is checked | Latest result |
|---|---|---|
| Source manifest | Every source file matches its SHA-256 hash; no stray files | Pass |
| Engine | 56 manifest files and 64 unit tests, unchanged since the engine was pinned | Pass |
| Maths properties | Max-min optimality and reserve identities against brute force (about 650 comparisons) | Pass |
| Backend suites | Ledger rules, HTTP journeys, API contract, recovery, security, and one test per bug found in the v0.9.4 audit, and seed care | 21/21 |
| Interface | TypeScript typecheck, unit tests, production build | 11/11 |
| Browser | 14 end-to-end scenarios × 2 demo profiles, including Tamil, file import, backup, restart, a new variety from first receipt to sharing, and seed care | 28/28 |
| Localization | English and Tamil have identical keys; 25 terms flagged for expert review | Pass |

These results are from Linux on 31 December 2026. The full run on macOS was last done for v0.9.3.

## 9. The interface

A dark, glassy, high-contrast theme with emerald, cyan and amber accents, defined in one CSS file (`app/frontend/src/styles/theme.css`) and copied to the fallback UI. Design choices:

- **Dark background with glowing accents** gives a modern, powerful look without images or web fonts, so it still works offline.
- **Contrast** is high on every surface, and there are high-contrast and reduced-motion modes.
- **The synthetic-data banner** stays amber and sticky, so nobody mistakes demo data for real records.
- **Plain words first.** Results are short sentences and tables; the exact record is one click away under "Technical details".
- **Tamil text** keeps normal letter spacing, because extra spacing can break Tamil glyph joining.

Pictures of the running app are in `docs/screenshots/`.

## 10. What is finished and what is not

| Working and tested on synthetic data | Not done (needs a decision, a reviewer or a partner) |
|---|---|
| Stock, germination tests, requests, fair sharing, loans, reserve, forecast, regeneration shortlist, storage check, field match, variety cards | Recording returned seed and topping up partly filled requests (rules C05 and B-PART) |
| Import, export, backup, restore, tamper check | Backup encryption and keeping credentials across restarts |
| English and Tamil interface | Tamil review by a native speaker who knows agriculture |
| Automated tests on Linux | v0.9.4 on macOS and Windows; low-cost laptops |
| | Feedback from a real seed bank; several computers sharing one bank |

## 11. Glossary

| Term | Meaning |
|---|---|
| Lot | One physical batch of seed of one variety |
| Eligible | Seed with a current passing quality test that is not held or quarantined |
| Reserve (R) | Seed that is never given out by choice |
| Commitment (C) | Seed already promised (for example, reserved for regeneration) |
| Relative service | Grams received ÷ grams requested |
| Max-min | Make the smallest relative service as large as possible |
| Largest remainder | Rounding method that keeps the total exact |
| Wilson interval | A confidence interval for a proportion that stays sensible near 0 and 1 |
| Idempotency | Sending the same request twice has the same effect as sending it once |
| Hash chain | Each audit record includes the hash of the previous one, so edits are detectable |

## 12. Questions to test your own understanding

1. Why does the ledger store `delta_grams` movements instead of a single "current stock" number per lot?
2. In the M2 packet example, show that giving A 5 packets and B 4 packets makes the worst case worse.
3. Why does the Wilson interval for `p = 0` still have a positive upper bound, and why is that the honest answer?
4. Which single HTTP header blocks a malicious site from showing VithaiGuard inside an invisible frame?
5. What could go wrong if expected loan returns were added to physical stock in M1?
