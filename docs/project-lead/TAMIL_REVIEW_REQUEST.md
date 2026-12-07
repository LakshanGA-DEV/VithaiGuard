# Tamil Review Request — VithaiGuard

**For:** a reviewer who reads and writes Tamil fluently and knows farming or seed-bank terms (an agronomy teacher, a KVK or TNAU extension worker, or an experienced seed saver).
**Time needed:** about 60–90 minutes.
**What to send back:** this file (or a copy) with the last column filled in.

## Where to find a reviewer near PSNACET, Dindigul

Contact details come from public web pages, some of them old. Check them on the official website before calling or emailing, and ask politely for the right person.

| Where | Why | Public contact (verify first) |
|---|---|---|
| ICAR Krishi Vigyan Kendra, Gandhigram (hosted by Gandhigram Rural Institute) | District farm-science centre; staff work with farmers in Tamil every day | KVK, Gandhigram – 624 302, Dindigul District; phone 0451-2452168; kvkdindigulpc@gmail.com (TNAU Agritech page) |
| School of Agriculture and Animal Science, Gandhigram Rural Institute | Agriculture faculty who publish on traditional seed preservation in Tamil Nadu | Gandhigram Rural Institute switchboard 0451-2452371 |
| PSNACET Tamil department or your faculty mentor | Can check language quality and introduce you to an agriculture contact | In person |
| CIRHEP (supports the Kaduvakurichi women's community seed bank) | Seed-bank practitioners who know the everyday Tamil terms | cirhepfe@gmail.com, +91 93458 08504 (Farmers' Rights seed-bank profile) |

**Tip:** a Tamil teacher plus a farm-science worker together is ideal: one checks the language, the other checks the farming meaning.

## Message to send the reviewer (English)

> Dear Sir/Madam,
>
> I am a second-year AI & ML student at PSNA College of Engineering and Technology (PSNACET), Dindigul, building VithaiGuard, a free, offline, Tamil-first tool to help community seed banks keep exact seed records and share scarce seed fairly. It is a prototype entered for RIDE 2027 (TNECFWA with RuTAG, IIT Madras).
>
> Could you check the Tamil wording of about 80 short labels and messages? For each row, please mark it correct or write a better phrase that a seed-bank coordinator in a village would understand. Section 1 needs new Tamil sentences; Sections 2 and 3 need checking. I will acknowledge your help in the project unless you prefer not to be named.
>
> Thank you very much.
> Lakshan G A

## Message to send the reviewer (Tamil draft — please check before sending)

> மதிப்பிற்குரிய ஐயா/அம்மா,
>
> நான் திண்டுக்கல் PSNA பொறியியல் மற்றும் தொழில்நுட்பக் கல்லூரியில் (PSNACET) செயற்கை நுண்ணறிவு மற்றும் இயந்திரக் கற்றல் இரண்டாம் ஆண்டு மாணவர். சமூக விதை வங்கிகள் விதை இருப்பைத் துல்லியமாகப் பதிவு செய்யவும், பற்றாக்குறையான விதையை நியாயமாகப் பகிர்ந்தளிக்கவும் உதவும் VithaiGuard என்ற இலவச, இணையமில்லாமல் இயங்கும், தமிழை முதன்மையாகக் கொண்ட கருவியை உருவாக்கி வருகிறேன். இது RIDE 2027 போட்டிக்கான முன்மாதிரி.
>
> சுமார் 80 சிறிய சொற்றொடர்களின் தமிழ் வடிவத்தைச் சரிபார்த்து உதவ முடியுமா? ஒவ்வொரு வரிசையிலும் சரி என்று குறிக்கவும், அல்லது கிராம விதை வங்கி ஒருங்கிணைப்பாளருக்குப் புரியும் சிறந்த சொற்றொடரை எழுதவும்.
>
> மிக்க நன்றி.
> லக்ஷன் G A

## Section 1 — Engine explanation messages with **no real Tamil yet** (write a translation)

These 15 entries currently show only a code name and "M2 விளக்கம் [VERIFY]" ("M2 explanation"). The English meaning is below; keep the `{placeholders}` exactly as written.

| # | Key | English meaning | Current Tamil | Your Tamil |
|---|---|---|---|---|
| 1 | `astra.code.INSUFFICIENT_CAPACITY` | INSUFFICIENT_CAPACITY: A mandatory minimum exceeds its demand bound or available units (capacity: {capacityUnits} units) | INSUFFICIENT_CAPACITY — M2 விளக்கம் [VERIFY] (கொள்ளளவு: {capacityUnits} அலகுகள்) | |
| 2 | `astra.code.LOT_EXCLUDED` | LOT_EXCLUDED: Lot failed snapshot eligibility or expiry check (lot: {lotId}) | LOT_EXCLUDED — M2 விளக்கம் [VERIFY] (தொகுதி: {lotId}) | |
| 3 | `astra.code.MISSING_OPENING` | MISSING_OPENING: Opening eligible quantity is unknown. | MISSING_OPENING — M1 விளக்கம் [VERIFY] | |
| 4 | `astra.code.NO_TRIGGER` | NO_TRIGGER: No urgency trigger is active (variety: {varietyId}) | NO_TRIGGER — M4 விளக்கம் [VERIFY] (இனம்: {varietyId}) | |
| 5 | `astra.code.PATH_FAILED` | PATH_FAILED: One or more realizations violated a path precondition; aggregate estimates suppressed (failed paths: {failedPaths}) | PATH_FAILED — M1 விளக்கம் [VERIFY] (தோல்வியடைந்த பாதைகள்: {failedPaths}) | |
| 6 | `astra.code.PLOT_LIMIT` | PLOT_LIMIT: Remaining plot resources cannot cover this candidate (variety: {varietyId}) | PLOT_LIMIT — M4 விளக்கம் [VERIFY] (இனம்: {varietyId}) | |
| 7 | `astra.code.PRECISION_TARGET` | PRECISION_TARGET: Monte Carlo horizon interval exceeds requested half-width (half-width: {halfWidth}) | PRECISION_TARGET — M1 விளக்கம் [VERIFY] (அரை-அகலம்: {halfWidth}) | |
| 8 | `astra.code.QUALITY_REVIEW` | QUALITY_REVIEW: Quality evidence is missing, stale, failed or below the approved threshold (variety: {varietyId}) | QUALITY_REVIEW — M4 விளக்கம் [VERIFY] (இனம்: {varietyId}) | |
| 9 | `astra.code.RATIONED` | RATIONED: Demand exceeds the issued quantity (unmet: {unmetGrams} g) | RATIONED — M2 விளக்கம் [VERIFY] (நிறைவேற்றப்படாதது: {unmetGrams} கி) | |
| 10 | `astra.code.RESERVE_BINDING` | RESERVE_BINDING: Removing the fixed floor would increase the usable capacity in whole allocation units (reserve: {reserveGrams} g) | RESERVE_BINDING — M2 விளக்கம் [VERIFY] (காப்பு: {reserveGrams} கி) | |
| 11 | `astra.code.RESERVE_DEFICIT` | RESERVE_DEFICIT: Existing commitments and reserve exceed eligible resources (deficit: {deficitGrams} g) | RESERVE_DEFICIT — M3 விளக்கம் [VERIFY] (பற்றாக்குறை: {deficitGrams} கி) | |
| 12 | `astra.code.SEED_LIMIT` | SEED_LIMIT: The representative sample exceeds unprotected eligible source stock (variety: {varietyId}) | SEED_LIMIT — M4 விளக்கம் [VERIFY] (இனம்: {varietyId}) | |
| 13 | `astra.code.STOCK_URGENT` | STOCK_URGENT: Eligible stock is at or below its reviewed threshold (variety: {varietyId}) | STOCK_URGENT — M4 விளக்கம் [VERIFY] (இனம்: {varietyId}) | |
| 14 | `astra.code.TIME_LIMIT` | TIME_LIMIT: Measured allocation computation exceeded its time budget; no lines are actionable (limit: {limitMs} ms) | TIME_LIMIT — M2 விளக்கம் [VERIFY] (வரம்பு: {limitMs} மி.வி) | |
| 15 | `astra.code.WINDOW_CLOSED` | WINDOW_CLOSED: Target planting window is unavailable (variety: {varietyId}) | WINDOW_CLOSED — M4 விளக்கம் [VERIFY] (இனம்: {varietyId}) | |

## Section 2 — Existing Tamil labels flagged `[VERIFY]` (check or correct)

| # | Key | English | Current Tamil | Correct? / Your Tamil |
|---|---|---|---|---|
| 1 | `audit.verify_btn` | Verify Audit Hash Chain & Ledger Consistency | தணிக்கை ஹாஷ் சங்கிலி & பேரேடு சரிபார் | |
| 2 | `import.commit` | Commit Atomic Batch | அணுத் தொகுப்பை உறுதிப்படுத்து | |
| 3 | `kpi.protected_reserve` | Fixed Emergency Reserve | அவசரகால பாதுகாப்பு இருப்பு | |
| 4 | `kpi.proxy_disclaimer` | Estimated Viability Proxy (Not Direct Physical Eligible Mass) | மதிப்பிடப்பட்ட முளைப்புத் திறன் அளவு (நேரடி தகுதி எடை அல்ல) | |
| 5 | `regen.commit` | Commit Regeneration Reservation | மறுஉற்பத்தி முன்பதிவு செய் | |
| 6 | `regen.harvest` | Record Measured Harvest | அளவிடப்பட்ட அறுவடையை பதிவு செய் | |
| 7 | `regen.sow` | Record Sowing Withdrawal | விதைப்பு எடுப்பை பதிவு செய் | |
| 8 | `regen.title` | Regeneration Lifecycle (OA-G01 / G04 / G05 / G09 / G10) | மறுஉற்பத்தி வாழ்க்கைச் சுழற்சி | |
| 9 | `status.hold_untested` | Hold (Untested) | சோதனை நிலுவையில் | |
| 10 | `status.quarantined` | Quarantined | தனிமைப்படுத்தப்பட்டது | |

## Section 3 — New dashboard labels added in v0.9.3 (check or correct)

These were drafted with AI help and have not been reviewed by a Tamil speaker.

| # | Key | English | Current Tamil | Correct? / Your Tamil |
|---|---|---|---|---|
| 1 | `dash.platform` | Community Seed Bank Platform | சமூக விதை வங்கித் தளம் | |
| 2 | `dash.subtitle` | Forecast · Allocate · Conserve · Regenerate | முன்கணிப்பு · ஒதுக்கீடு · பாதுகாப்பு · மறுஉற்பத்தி | |
| 3 | `dash.offline_title` | Offline mode | இணையமில்லா முறை | |
| 4 | `dash.offline_sub` | Working locally on this computer | இந்தக் கணினியில் உள்ளூரில் இயங்குகிறது | |
| 5 | `dash.seed_bank` | Community Seed Bank | சமூக விதை வங்கி | |
| 6 | `dash.season` | Season | பருவம் | |
| 7 | `dash.usable_seed` | Total Usable Seed | பயன்படுத்தக்கூடிய மொத்த விதை | |
| 8 | `dash.of_physical` | of {total} physical | மொத்த இருப்பு {total} இல் | |
| 9 | `dash.reserve_stock` | Reserve Stock | பாதுகாப்பு இருப்பு | |
| 10 | `dash.pct_of_usable` | {pct}% of usable seed | பயன்படுத்தக்கூடிய விதையில் {pct}% | |
| 11 | `dash.open_demand` | Open Demand | நிலுவையிலுள்ள தேவை | |
| 12 | `dash.requests_count` | {count} open requests | {count} நிலுவைக் கோரிக்கைகள் | |
| 13 | `dash.shortfall_now` | Shortfall at Current Stock | தற்போதைய இருப்பில் பற்றாக்குறை | |
| 14 | `dash.shortfall_hint` | Demand minus seed available above the reserve | பாதுகாப்பு இருப்புக்கு மேல் கிடைக்கும் விதையைக் கழித்த தேவை | |
| 15 | `dash.forecast_title` | Multi-Season Forecast | பல பருவ முன்கணிப்பு | |
| 16 | `dash.forecast_sub` | Latest shortage simulation (M1): mean closing stock and unmet demand per season | சமீபத்திய பற்றாக்குறை உருவகப்படுத்தல் (M1): ஒவ்வொரு பருவத்தின் சராசரி இறுதி இருப்பும் நிறைவேறாத தேவையும் | |
| 17 | `dash.no_simulation` | No simulation yet. Run a shortage simulation in Planning & Conservation to see the forecast here. | இன்னும் உருவகப்படுத்தல் இல்லை. முன்கணிப்பை இங்கே காண, திட்டமிடல் மற்றும் பாதுகாப்பு பகுதியில் பற்றாக்குறை உருவகப்படுத்தலை இயக்கவும். | |
| 18 | `dash.closing_stock` | Mean closing stock | சராசரி இறுதி இருப்பு | |
| 19 | `dash.unmet` | Mean unmet demand | சராசரி நிறைவேறாத தேவை | |
| 20 | `dash.season_n` | Season +{n} | பருவம் +{n} | |
| 21 | `dash.scenarios_title` | Scenario Comparison | சூழ்நிலை ஒப்பீடு | |
| 22 | `dash.scenarios_sub` | Your last three simulation runs | உங்கள் கடைசி மூன்று உருவகப்படுத்தல்கள் | |
| 23 | `dash.shortage_risk` | Shortage risk (any season) | பற்றாக்குறை அபாயம் (ஏதேனும் ஒரு பருவத்தில்) | |
| 24 | `dash.ci95` | 95% interval | 95% இடைவெளி | |
| 25 | `dash.reserve_title` | Reserve & Allocation Impact | பாதுகாப்பு இருப்பும் ஒதுக்கீட்டுத் தாக்கமும் | |
| 26 | `dash.reserve_scope` | Planning default variety and season | திட்டமிடலுக்கான இயல்புநிலை ரகமும் பருவமும் | |
| 27 | `dash.reserve_health` | Reserve Health | இருப்பு நிலை | |
| 28 | `dash.reserve_target` | Reserve target | இருப்பு இலக்கு | |
| 29 | `dash.reserve_protected` | Protected now | தற்போது பாதுகாக்கப்பட்டது | |
| 30 | `dash.allocatable` | Available to allocate | ஒதுக்கக் கிடைப்பது | |
| 31 | `dash.status_adequate` | Adequate | போதுமானது | |
| 32 | `dash.status_at_risk` | At risk | அபாயத்தில் | |
| 33 | `dash.regen_title` | Regeneration Outlook | மறுஉற்பத்தி நிலவரம் | |
| 34 | `dash.lots_need_test` | Lots awaiting a quality test | தரச் சோதனைக்குக் காத்திருக்கும் தொகுதிகள் | |
| 35 | `dash.insights_title` | Key Insights | முக்கியக் குறிப்புகள் | |
| 36 | `dash.insight_reserve_ok` | Reserve is fully protected ({protected} of {target}). | பாதுகாப்பு இருப்பு முழுமையாகப் பாதுகாக்கப்பட்டுள்ளது ({target} இல் {protected}). | |
| 37 | `dash.insight_reserve_low` | Reserve is short by {gap}. | பாதுகாப்பு இருப்பில் {gap} குறைவு. | |
| 38 | `dash.insight_shortfall` | Open demand exceeds seed available above the reserve by {gap}. | பாதுகாப்பு இருப்புக்கு மேல் கிடைக்கும் விதையை விட நிலுவைத் தேவை {gap} அதிகம். | |
| 39 | `dash.insight_no_shortfall` | Current stock above the reserve covers all open demand. | பாதுகாப்பு இருப்புக்கு மேலுள்ள தற்போதைய விதை, நிலுவையிலுள்ள எல்லாத் தேவையையும் ஈடுசெய்கிறது. | |
| 40 | `dash.insight_held` | Lots held or quarantined (cannot be issued): {count}. | நிறுத்தி வைக்கப்பட்ட அல்லது தனிமைப்படுத்தப்பட்ட தொகுதிகள் (வழங்க இயலாது): {count}. | |
| 41 | `dash.insight_sim` | Latest simulation: {pct}% chance of a shortage in at least one season. | சமீபத்திய உருவகப்படுத்தல்: குறைந்தது ஒரு பருவத்தில் பற்றாக்குறை ஏற்பட {pct}% வாய்ப்பு. | |

## After the review

Send the filled-in file back. The corrections go into `app/localization/ta.json`, the `[VERIFY]` markers are removed for approved entries, and the browser test that counts `[VERIFY]` flags (test 03) is updated to the new count in the same change.
