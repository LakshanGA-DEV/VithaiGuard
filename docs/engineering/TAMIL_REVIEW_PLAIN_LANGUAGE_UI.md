# Tamil review: plain-language interface text

These 392 strings are new or reworded in v0.9.4 and have not yet been checked by a Tamil-speaking reviewer.
Edit the text in `app/localization/ta.json`, then run `python3 localization/validate_translations.py` from `app/`.

| Key | English | Tamil |
|---|---|---|
| `action.approve_allocation` | Approve | ஒப்புதல் அளி |
| `action.commit_import` | Import | இறக்குமதி செய் |
| `action.create_backup` | Make a backup (administrator) | காப்பு நகல் எடு (நிர்வாகி) |
| `action.create_variety` | Add variety | வகையைச் சேர் |
| `action.draft_allocation` | Suggest a fair share | நியாயமான பங்கீட்டைப் பரிந்துரை |
| `action.export_csv` | Download stock list (CSV) | இருப்புப் பட்டியலைப் பதிவிறக்கு (CSV) |
| `action.load_settings` | Show settings | அமைப்புகளைக் காட்டு |
| `action.new_idempotency_key` | Start a new entry | புதிய பதிவைத் தொடங்கு |
| `action.preview_import` | Check the file | கோப்பைச் சரிபார் |
| `action.record_receipt` | Save seed receipt | விதை வரவைச் சேமி |
| `action.register_request` | Save request | கோரிக்கையைச் சேமி |
| `action.restore_backup` | Restore this backup | இந்தக் காப்பை மீட்டெடு |
| `action.run_conservation` | Suggest what to grow | எதை விளைவிப்பது எனப் பரிந்துரை |
| `action.run_reserve` | Check the reserve | அவசர இருப்பைச் சரிபார் |
| `action.run_simulation` | Run the forecast | முன்னோட்டத்தை இயக்கு |
| `action.submit_adjustment` | Save stock change | இருப்பு மாற்றத்தைச் சேமி |
| `action.submit_test` | Save test result | சோதனை முடிவைச் சேமி |
| `action.verify_audit` | Check records for tampering | பதிவுகள் மாற்றப்பட்டுள்ளனவா எனச் சரிபார் |
| `action.verify_backup` | Check the backup (changes nothing) | காப்பைச் சரிபார் (எதுவும் மாறாது) |
| `astra.code.INSUFFICIENT_CAPACITY` | INSUFFICIENT_CAPACITY: A required minimum is more than what is available (capacity: {capacityUnits} units) | கட்டாயக் குறைந்தபட்ச அளவு கிடைப்பதை விட அதிகம் (கொள்ளளவு: {capacityUnits} அலகுகள்) [VERIFY] |
| `astra.code.LOT_EXCLUDED` | LOT_EXCLUDED: Lot {lotId} was left out: not tested, on hold or expired | {lotId} தொகுதி சேர்க்கப்படவில்லை: சோதிக்கப்படவில்லை, நிறுத்தத்தில் அல்லது காலாவதி [VERIFY] |
| `astra.code.NO_TRIGGER` | NO_TRIGGER: No need to grow it out right now ({varietyId}) | இப்போது மீண்டும் விளைவிக்கத் தேவையில்லை ({varietyId}) [VERIFY] |
| `astra.code.PLOT_LIMIT` | PLOT_LIMIT: Not enough plots left for this variety ({varietyId}) | இந்த வகைக்குப் போதுமான நிலப்பகுதி இல்லை ({varietyId}) [VERIFY] |
| `astra.code.QUALITY_REVIEW` | QUALITY_REVIEW: The germination test is missing, old or failed ({varietyId}) | முளைப்புச் சோதனை இல்லை, பழையது அல்லது தோல்வி ({varietyId}) [VERIFY] |
| `astra.code.RATIONED` | RATIONED: Not enough for everyone: {unmetGrams} g of requests cannot be met | அனைவருக்கும் போதவில்லை: {unmetGrams} கி கோரிக்கையை நிறைவேற்ற முடியாது [VERIFY] |
| `astra.code.RESERVE_BINDING` | RESERVE_BINDING: The emergency reserve of {reserveGrams} g was kept back, so less could be shared | {reserveGrams} கி அவசர இருப்பு ஒதுக்கி வைக்கப்பட்டதால் பகிர்வு குறைந்தது [VERIFY] |
| `astra.code.SEED_LIMIT` | SEED_LIMIT: There is not enough free seed outside the reserve for a proper sample ({varietyId}) | அவசர இருப்பைத் தவிர்த்து போதுமான மாதிரி விதை இல்லை ({varietyId}) [VERIFY] |
| `astra.code.STOCK_URGENT` | STOCK_URGENT: Stock of this variety is running very low ({varietyId}) | இந்த வகையின் இருப்பு மிகவும் குறைவாக உள்ளது ({varietyId}) [VERIFY] |
| `astra.code.WINDOW_CLOSED` | WINDOW_CLOSED: It is too late to sow for this season ({varietyId}) | இந்தப் பருவத்தில் விதைக்கும் காலம் முடிந்துவிட்டது ({varietyId}) [VERIFY] |
| `auth.bootstrap_admin` | New administrator passphrase | புதிய நிர்வாகி கடவுச்சொற்றொடர் |
| `auth.bootstrap_admin_placeholder` | At least 12 characters | குறைந்தது 12 எழுத்துகள் |
| `auth.bootstrap_coord` | New coordinator PIN | புதிய ஒருங்கிணைப்பாளர் PIN |
| `auth.bootstrap_coord_placeholder` | At least 8 characters | குறைந்தது 8 எழுத்துகள் |
| `auth.bootstrap_submit` | Save | சேமி |
| `auth.bootstrap_toggle` | First time here? Set the PIN and passphrase | முதல் முறையா? PIN மற்றும் கடவுச்சொற்றொடரை அமைக்கவும் |
| `auth.exchange_token` | Start | தொடங்கு |
| `auth.initial_prompt` | Sign in with the one-time start code to begin. | தொடங்க, ஒருமுறை தொடக்கக் குறியீட்டைக் கொண்டு உள்நுழையவும். |
| `auth.logged_out` | Signed out. Restart VithaiGuard to sign in again. | வெளியேறிவிட்டீர்கள். மீண்டும் உள்நுழைய VithaiGuard-ஐ மீண்டும் தொடங்கவும். |
| `auth.login_title` | Sign in | உள்நுழைவு |
| `auth.role_cred_placeholder` | PIN or passphrase for that role | அந்தப் பங்கின் PIN அல்லது கடவுச்சொற்றொடர் |
| `auth.role_unlocked` | Unlocked. | திறக்கப்பட்டது. |
| `auth.session_established` | Signed in to view. | பார்வைக்காக உள்நுழைந்தீர்கள். |
| `auth.unlock_admin` | Unlock as administrator | நிர்வாகியாகத் திற |
| `auth.unlock_coordinator` | Unlock as coordinator | ஒருங்கிணைப்பாளராகத் திற |
| `banner.synthetic` | DEMONSTRATION WITH SYNTHETIC (MADE-UP) DATA — not for real seed-bank decisions | செயற்கைத் (கற்பனைத்) தரவுடன் செயல்விளக்கம் — உண்மையான விதை வங்கி முடிவுகளுக்கு அல்ல |
| `col.contractual_due_g` | To return (g) | திருப்பித் தர வேண்டியது (கி) |
| `col.credited_g` | Returned (g) | திரும்பியது (கி) |
| `col.eligibility` | Status | நிலை |
| `col.eligible_g` | Can be given out (g) | வழங்கக்கூடியது (கி) |
| `col.fulfilled_g` | Given (g) | வழங்கியது (கி) |
| `col.group_code` | Farmer or group code | விவசாயி அல்லது குழுக் குறியீடு |
| `col.lot_code` | Lot | தொகுதி |
| `col.outstanding_g` | Still due (g) | இன்னும் நிலுவை (கி) |
| `col.physical_g` | In store (g) | கையிருப்பு (கி) |
| `col.quality` | Germination test | முளைப்புச் சோதனை |
| `col.remaining_g` | Still waiting (g) | காத்திருப்பது (கி) |
| `col.requested_g` | Seed asked for (g) | கேட்ட விதை (கி) |
| `col.reserved_g` | Set aside to grow (g) | விளைவிக்க ஒதுக்கியது (கி) |
| `dashboard.auth_prompt` | Sign in to see your seed stock. | விதை இருப்பைப் பார்க்க உள்நுழையவும். |
| `distribution.approve_failed` | Approval failed | ஒப்புதல் தோல்வியடைந்தது |
| `distribution.approved` | Approved. Stock and loans are updated. | ஒப்புதல் அளிக்கப்பட்டது. இருப்பும் கடன்களும் புதுப்பிக்கப்பட்டன. |
| `distribution.draft_created` | Suggestion ready. Check it, then approve. | பரிந்துரை தயார். பார்த்துவிட்டு ஒப்புதல் அளிக்கவும். |
| `distribution.draft_failed` | Could not make a suggestion | பரிந்துரையை உருவாக்க முடியவில்லை |
| `distribution.expected_rev_aria` | Record version this suggestion was made from | இந்தப் பரிந்துரை உருவான பதிவுப் பதிப்பு |
| `distribution.idem_key_aria` | Approval key (stops double issue) | ஒப்புதல் விசை (இருமுறை வழங்குவதைத் தடுக்கும்) |
| `distribution.loans_title` | Seed loans | விதைக் கடன்கள் |
| `distribution.m2_title` | 2. Share the seed fairly | 2. விதையை நியாயமாகப் பகிர் |
| `distribution.register_request_title` | 1. Note down a farmer's request | 1. விவசாயியின் கோரிக்கையைப் பதிவு செய் |
| `distribution.request_failed` | Request could not be saved | கோரிக்கையைச் சேமிக்க முடியவில்லை |
| `distribution.request_registered` | Request saved. | கோரிக்கை சேமிக்கப்பட்டது. |
| `error.simulation_rejected` | The forecast could not be run with these values. | இந்த மதிப்புகளுடன் முன்கணிப்பை இயக்க முடியவில்லை. |
| `error.stale_proposal` | The records changed after this suggestion was made. Get a new suggestion, then approve it. | இந்தப் பரிந்துரைக்குப் பிறகு பதிவுகள் மாறிவிட்டன. புதிய பரிந்துரை பெற்று அதை அனுமதிக்கவும். |
| `inventory.adj_grams_aria` | Weight (g) | எடை (கி) |
| `inventory.adj_idem_aria` | Entry key (stops double saving) | பதிவு விசை (இருமுறை சேமிப்பதைத் தடுக்கும்) |
| `inventory.adj_kind_aria` | What happened? | என்ன நடந்தது? |
| `inventory.adj_reason_aria` | Reason | காரணம் |
| `inventory.adj_target_movement_aria` | Record number of the entry to reverse | மாற்றியமைக்க வேண்டிய பதிவின் எண் |
| `inventory.adjustment_recorded` | Stock change saved. | இருப்பு மாற்றம் சேமிக்கப்பட்டது. |
| `inventory.create_variety_title` | New variety | புதிய வகை |
| `inventory.enforce_whole_packets` | Give out only in whole 500 g packets | முழு 500 கி பொட்டலங்களாக மட்டும் வழங்கு |
| `inventory.filter_all` | All statuses | அனைத்து நிலைகளும் |
| `inventory.filter_aria` | Filter by status | நிலை வாரியாக வடிகட்டு |
| `inventory.germ_count` | Seeds that sprouted | முளைத்த விதைகள் |
| `inventory.lot_code_placeholder` | For example LOT-2026-09 | எடுத்துக்காட்டு LOT-2026-09 |
| `inventory.record_receipt_title` | A. Seed has arrived | A. விதை வந்துள்ளது |
| `inventory.record_test_title` | B. Germination test | B. முளைப்புச் சோதனை |
| `inventory.sample_grams` | Seed used up by the test (g) | சோதனையில் பயன்பட்ட விதை (கி) |
| `inventory.stock_adjustment_title` | C. Seed lost or an entry to correct | C. விதை இழப்பு அல்லது பதிவுத் திருத்தம் |
| `inventory.test_recorded` | Test result saved. | சோதனை முடிவு சேமிக்கப்பட்டது. |
| `inventory.tested_count` | Seeds tested | சோதித்த விதைகள் |
| `inventory.title` | Seed in the store | சேமிப்பில் உள்ள விதை |
| `inventory.var_code_aria` | Short code | சுருக்கக் குறியீடு |
| `inventory.var_code_placeholder` | For example V-NEW | எடுத்துக்காட்டு V-NEW |
| `inventory.var_name_en_aria` | Name in English | ஆங்கிலப் பெயர் |
| `inventory.var_name_ta_aria` | Name in Tamil | தமிழ்ப் பெயர் |
| `planning.m1_done` | Forecast complete. | முன்னோட்டம் முடிந்தது. |
| `planning.m1_failed` | Forecast failed | முன்னோட்டம் தோல்வியடைந்தது |
| `planning.m1_nonpacket_ready` | This loose-seed variety can be forecast. | இந்தத் தளர்வான விதை வகைக்கு முன்னோட்டம் பார்க்கலாம். |
| `planning.m1_packet_unsupported` | The forecast works only for loose seed, not whole packets. Choose a loose-seed variety. | முன்னோட்டம் தளர்வான விதைக்கு மட்டுமே; முழு பொட்டலங்களுக்கு அல்ல. தளர்வான விதை வகையைத் தேர்வு செய்யவும். |
| `planning.m3_failed` | Reserve check failed | அவசர இருப்புச் சோதனை தோல்வியடைந்தது |
| `planning.m3_loaded` | Reserve check complete. | அவசர இருப்புச் சோதனை முடிந்தது. |
| `planning.m4_done` | Grow-out suggestion ready. | மீண்டும் விளைவிக்கும் பரிந்துரை தயார். |
| `planning.m4_failed` | Grow-out suggestion failed | பரிந்துரை தோல்வியடைந்தது |
| `planning.mode_nonpacket` | loose seed | தளர்வான விதை |
| `planning.mode_packet` | whole packets, no forecast | முழு பொட்டலங்கள், முன்னோட்டம் இல்லை |
| `planning.paths_aria` | Number of trial runs | சோதனை ஓட்டங்களின் எண்ணிக்கை |
| `planning.plots_aria` | Plots available | கிடைக்கும் நிலப்பகுதிகள் |
| `planning.seed_aria` | Random seed (same number repeats the same run) | சீரற்ற எண் விதை (அதே எண் அதே ஓட்டத்தைத் தரும்) |
| `planning.window_aria` | Days left to sow | விதைக்க மீதமுள்ள நாட்கள் |
| `policy.bpart_locked` | Top up a partly filled request (locked) | பகுதியாக நிறைவேறிய கோரிக்கையை நிரப்பு (பூட்டப்பட்டது) |
| `policy.bpart_locked_title` | Waiting for approval of rule B-PART | B-PART விதி ஒப்புதலுக்காகக் காத்திருக்கிறது |
| `policy.c05_locked` | Record a seed return (locked) | விதை திருப்பத்தைப் பதிவு செய் (பூட்டப்பட்டது) |
| `policy.c05_locked_title` | Waiting for approval of rule C05 | C05 விதி ஒப்புதலுக்காகக் காத்திருக்கிறது |
| `policy.gated_desc` | Recording seed returns and topping up partly filled requests are locked until the rules are approved. | விதிகள் ஒப்புதல் பெறும்வரை விதை திருப்பப் பதிவும் பகுதிக் கோரிக்கை நிரப்புதலும் பூட்டப்பட்டுள்ளன. |
| `policy.gated_title` | Not available yet | இன்னும் கிடைக்காதவை |
| `reports.audit_done` | Record check finished. | பதிவுச் சோதனை முடிந்தது. |
| `reports.backup_done` | Backup saved. | காப்பு நகல் சேமிக்கப்பட்டது. |
| `reports.backup_logical_aria` | Records fingerprint (optional) | பதிவுகளின் அடையாளக் குறி (விருப்பம்) |
| `reports.backup_path_aria` | Backup file | காப்புக் கோப்பு |
| `reports.backup_sha_aria` | File fingerprint (SHA-256) | கோப்பு அடையாளக் குறி (SHA-256) |
| `reports.commit_done` | File imported. | கோப்பு இறக்குமதி செய்யப்பட்டது. |
| `reports.csv_aria` | CSV text | CSV உரை |
| `reports.csv_loaded` | File loaded. Check it before importing. | கோப்பு ஏற்றப்பட்டது. இறக்குமதி செய்யும் முன் சரிபார்க்கவும். |
| `reports.csv_placeholder` | Or paste CSV text here (English or Tamil headings) | அல்லது CSV உரையை இங்கே ஒட்டவும் (ஆங்கிலம் அல்லது தமிழ்த் தலைப்புகள்) |
| `reports.import_title` | Bring in records from a spreadsheet | விரிதாளிலிருந்து பதிவுகளைக் கொண்டு வா |
| `reports.preview_done` | File checked. | கோப்பு சரிபார்க்கப்பட்டது. |
| `reports.restore_done` | Backup restored. | காப்பு மீட்டெடுக்கப்பட்டது. |
| `reports.system_title` | Reports, checks and backup | அறிக்கைகள், சோதனைகள், காப்பு |
| `reports.template_aria` | Kind of record | பதிவு வகை |
| `reports.upload_file` | CSV or Excel file | CSV அல்லது Excel கோப்பு |
| `reports.verify_backup_done` | Backup check passed. | காப்புச் சோதனை வெற்றி. |
| `reports.verify_backup_failed` | Backup check failed | காப்புச் சோதனை தோல்வி |
| `reports.xlsx_loaded` | File loaded. Check it before importing. | கோப்பு ஏற்றப்பட்டது. இறக்குமதி செய்யும் முன் சரிபார்க்கவும். |
| `settings.title` | Settings and locked rules | அமைப்புகளும் பூட்டப்பட்ட விதிகளும் |
| `inventory.adj_status_label` | Entry status | பதிவின் நிலை |
| `dash.reserve_stock` | Emergency Reserve Target | அவசர இருப்பு இலக்கு |
| `dash.shortfall_hint` | Added up variety by variety, after keeping each reserve | ஒவ்வொரு வகையின் அவசர இருப்பையும் காத்து, வகை வாரியாகக் கூட்டப்பட்டது |
| `dash.forecast_sub` | Your latest forecast: seed left and requests not met, season by season | சமீபத்திய முன்னோட்டம்: பருவ வாரியாக மீதி விதையும் நிறைவேறாத கோரிக்கையும் |
| `dash.no_simulation` | No forecast yet. Run one in Planning & Conservation to see it here. | இன்னும் முன்னோட்டம் இல்லை. 'திட்டமிடல் மற்றும் பாதுகாப்பு' பகுதியில் ஒன்றை இயக்கவும். |
| `dash.scenarios_sub` | Your last three forecasts | கடைசி மூன்று முன்னோட்டங்கள் |
| `dash.lots_need_test` | Lots that need a germination test | முளைப்புச் சோதனை தேவைப்படும் தொகுதிகள் |
| `dash.insight_sim` | Latest forecast: {pct}% chance of a shortage in at least one season. | சமீபத்திய முன்னோட்டம்: குறைந்தது ஒரு பருவத்தில் பற்றாக்குறை வாய்ப்பு {pct}%. |
| `share.code_hint` | Use a code, not a personal name. | நபரின் பெயர் அல்ல, ஒரு குறியீட்டைப் பயன்படுத்தவும். |
| `forecast.variety` | Seed variety | விதை வகை |
| `share.help` | The app suggests a split that protects the reserve and gives everyone as equal a share as possible. Nothing changes until you approve. | அவசர இருப்பைக் காத்து, அனைவருக்கும் இயன்றவரை சமமான பங்கு கிடைக்கும்படி செயலி பரிந்துரைக்கும். நீங்கள் ஒப்புதல் அளிக்கும்வரை எதுவும் மாறாது. |
| `share.approve_total` | Approve and issue {grams} | ஒப்புதல் அளித்து {grams} வழங்கு |
| `share.summary` | Give out {issued} of {asked} asked for | கேட்கப்பட்ட {asked} இல் {issued} வழங்கவும் |
| `share.will_get` | Will get (g) | கிடைப்பது (கி) |
| `share.met` | Share met | நிறைவேறிய பங்கு |
| `share.from_lot` | From lot | எந்தத் தொகுதி |
| `share.safety` | Approval safety check | ஒப்புதல் பாதுகாப்புச் சோதனை |
| `share.issued` | {grams} issued as {count} loan(s) | {count} கடன்(களாக) {grams} வழங்கப்பட்டது |
| `share.see_loans` | The loans and return dates are listed below. | கடன்களும் திருப்பித் தரும் நாட்களும் கீழே உள்ளன. |
| `col.due_date` | Due date | திருப்பித் தரும் நாள் |
| `lots.blocked_hint` | No approved quality rule for this variety, or the test or expiry date is out of date. | இந்த வகைக்கு ஒப்புதல் பெற்ற தர விதி இல்லை, அல்லது சோதனை/காலாவதி தேதி கடந்துவிட்டது. |
| `lots.new_variety_hint` | Not listed? Add it under "New variety" below. | பட்டியலில் இல்லையா? கீழே "புதிய வகை" பகுதியில் சேர்க்கவும். |
| `lots.weight` | Weight received (g) | பெறப்பட்ட எடை (கி) |
| `lots.receipt_next` | Next: record a germination test. The seed stays on hold until it passes. | அடுத்து: முளைப்புச் சோதனையைப் பதிவு செய்யவும். தேர்ச்சி பெறும்வரை விதை நிறுத்தி வைக்கப்படும். |
| `lots.germ_percent` | {pct}% sprouted | {pct}% முளைத்தது |
| `lots.test_result` | Test result: {verdict}, {pct}% sprouted | சோதனை முடிவு: {verdict}, {pct}% முளைத்தது |
| `lots.test_used` | {grams} used by the test has been taken off the stock. | சோதனையில் பயன்பட்ட {grams} இருப்பிலிருந்து கழிக்கப்பட்டது. |
| `lots.variety_id` | Record ID (optional) | பதிவு அடையாளம் (விருப்பம்) |
| `lots.variety_id_hint` | Made from the short code if left empty. | காலியாக விட்டால் சுருக்கக் குறியீட்டிலிருந்து உருவாகும். |
| `col.season` | Season | பருவம் |
| `lots.adj_saved` | Stock change saved | இருப்பு மாற்றம் சேமிக்கப்பட்டது |
| `lots.record_number` | Record number (needed only to reverse it): | பதிவு எண் (மாற்றியமைக்க மட்டும் தேவை): |
| `next.test` | {count} lot(s) need a germination test before the seed can be given out. | {count} தொகுதி(களுக்கு) முளைப்புச் சோதனை செய்த பிறகே விதை வழங்க முடியும். |
| `next.test_action` | Record a test | சோதனையைப் பதிவு செய் |
| `next.share` | {count} farmer request(s) are waiting. Get a fair-share suggestion and approve it. | {count} விவசாயி கோரிக்கை(கள்) காத்திருக்கின்றன. நியாயமான பங்கீட்டுப் பரிந்துரை பெற்று ஒப்புதல் அளிக்கவும். |
| `next.share_action` | Share out seed | விதையைப் பகிர் |
| `next.forecast` | Check whether seed could run short in the coming seasons. | வரும் பருவங்களில் விதை பற்றாமல் போகுமா எனப் பார்க்கவும். |
| `next.forecast_action` | Run a forecast | முன்னோட்டம் பார் |
| `next.backup` | Keep a safe copy of your records after the day's work. | நாள் வேலைக்குப் பிறகு பதிவுகளின் பாதுகாப்பு நகலை எடுக்கவும். |
| `next.backup_action` | Back up | காப்பு எடு |
| `next.title` | What to do next | அடுத்து என்ன செய்வது |
| `dash.trial_runs` | {count} trial runs | {count} சோதனை ஓட்டங்கள் |
| `forecast.short_yes` | Short | பற்றாது |
| `forecast.short_no` | Enough | போதும் |
| `forecast.fixed_note` | One fixed scenario, not a probability | ஒரே நிலையான சூழல்; இது நிகழ்தகவு அல்ல |
| `balance.title` | Stock by variety | வகை வாரியான விதை இருப்பு |
| `balance.short` | Short by {gap} | {gap} பற்றாக்குறை |
| `balance.ok` | Enough | போதுமானது |
| `balance.in_store` | In store | கையிருப்பு |
| `balance.can_issue` | Can be given out | வழங்கக்கூடியது |
| `balance.asked` | Asked for | கேட்கப்பட்டது |
| `balance.reserve` | Kept as reserve | அவசர இருப்பு |
| `activity.title` | Recent activity | சமீபத்திய செயல்பாடுகள் |
| `activity.empty` | Nothing has been recorded yet. | இன்னும் எதுவும் பதிவு செய்யப்படவில்லை. |
| `activity.what` | What happened | என்ன நடந்தது |
| `activity.who` | Who | யார் |
| `activity.when` | When | எப்போது |
| `reserve.title` | 1. Is the emergency reserve safe? | 1. அவசர இருப்பு பாதுகாப்பாக உள்ளதா? |
| `reserve.help` | Checks the seed kept aside for a bad season, for {variety}. | {variety} வகையின் மோசமான பருவத்துக்கான சேமிப்பைச் சரிபார்க்கிறது. |
| `reserve.result` | {protected} is protected in the reserve | அவசர இருப்பில் {protected} பாதுகாப்பாக உள்ளது |
| `reserve.eligible` | Usable seed in store | சேமிப்பில் பயன்படுத்தக்கூடிய விதை |
| `reserve.free` | Free to share this season | இந்தப் பருவத்தில் பகிரக்கூடியது |
| `reserve.deficit` | Shortage in the reserve | அவசர இருப்பில் பற்றாக்குறை |
| `forecast.title` | 2. Could seed run short in coming seasons? | 2. வரும் பருவங்களில் விதை பற்றாமல் போகுமா? |
| `forecast.need` | Seed farmers will ask for each season (g) | ஒவ்வொரு பருவமும் விவசாயிகள் கேட்கும் விதை (கி) |
| `forecast.open_requests` | Open requests now: {grams} | தற்போதைய கோரிக்கைகள்: {grams} |
| `forecast.return` | Loans returned in a normal season (%) | சாதாரண பருவத்தில் திரும்பும் கடன் (%) |
| `forecast.loss` | Stored seed lost each season (%) | ஒவ்வொரு பருவமும் சேமிப்பில் இழக்கும் விதை (%) |
| `forecast.poor_chance` | Chance of a poor season (%) | மோசமான பருவம் வரும் வாய்ப்பு (%) |
| `forecast.poor_hint` | 0 means only the normal season is tested. | 0 என்றால் சாதாரண பருவம் மட்டும் சோதிக்கப்படும். |
| `forecast.poor_return` | Loans returned in a poor season (%) | மோசமான பருவத்தில் திரும்பும் கடன் (%) |
| `forecast.advanced` | Advanced settings | மேம்பட்ட அமைப்புகள் |
| `forecast.fixed_short` | Seed runs short under these assumptions | இந்த அனுமானங்களில் விதை பற்றாக்குறை ஏற்படும் |
| `forecast.fixed_ok` | Seed is enough under these assumptions | இந்த அனுமானங்களில் விதை போதுமானது |
| `forecast.risk` | {pct}% chance of running short in at least one season | குறைந்தது ஒரு பருவத்தில் பற்றாக்குறை வாய்ப்பு {pct}% |
| `forecast.range` | Likely range: {low}% to {high}% | சாத்தியமான வரம்பு: {low}% முதல் {high}% வரை |
| `forecast.closing` | Seed left at the end (average) | பருவ முடிவில் மீதி (சராசரி) |
| `forecast.unmet` | Requests not met (average) | நிறைவேறாத கோரிக்கை (சராசரி) |
| `forecast.returned` | Seed returned (average) | திரும்பிய விதை (சராசரி) |
| `forecast.disclaimer` | A what-if preview from your assumptions, not a weather or yield prediction. | உங்கள் அனுமானங்களின் அடிப்படையிலான முன்னோட்டம்; வானிலை அல்லது மகசூல் கணிப்பு அல்ல. |
| `growout.title` | 3. What should be grown again to keep the seed alive? | 3. விதை அழியாமல் இருக்க எதை மீண்டும் விளைவிக்க வேண்டும்? |
| `growout.lot` | Take seed from lot | எந்தத் தொகுதியிலிருந்து விதை எடுப்பது |
| `growout.result` | Suggested grow-out | மீண்டும் விளைவிக்கப் பரிந்துரை |
| `growout.none` | No grow-out can be suggested right now | இப்போது மீண்டும் விளைவிக்கப் பரிந்துரை இல்லை |
| `growout.line` | {plots} plot(s), set aside {grams} from lot {lot} | {plots} நிலப்பகுதி, {lot} தொகுதியிலிருந்து {grams} ஒதுக்கவும் |
| `growout.note` | This is a suggestion only. No seed has been set aside. | இது பரிந்துரை மட்டுமே. எந்த விதையும் ஒதுக்கப்படவில்லை. |
| `auth.signed_in_as` | Signed in as {role} | {role} ஆக உள்நுழைந்துள்ளீர்கள் |
| `auth.change_role` | Change role | பங்கை மாற்று |
| `auth.step1` | Step 1: one-time start code | படி 1: ஒருமுறை தொடக்கக் குறியீடு |
| `auth.step1_hint` | Copy the "Launcher Token" shown in the window where VithaiGuard was started. | VithaiGuard தொடங்கிய சாளரத்தில் காட்டப்படும் "Launcher Token"-ஐ நகலெடுக்கவும். |
| `auth.step2` | Step 2: your role | படி 2: உங்கள் பங்கு |
| `auth.step2_hint` | Needed to record changes. Viewing works without it. | பதிவுகளை மாற்ற இது தேவை. பார்க்க மட்டும் தேவையில்லை. |
| `auth.step2_wait` | Available after step 1. | படி 1-க்குப் பிறகு கிடைக்கும். |
| `backup.confirm_no` | Cancel | ரத்து செய் |
| `ui.technical_details` | Technical details | தொழில்நுட்ப விவரங்கள் |
| `ui.not_saved` | Not saved | சேமிக்கப்படவில்லை |
| `tpl.01` | Seed received (adds stock) | விதை வரவு (இருப்பு கூடும்) |
| `tpl.02` | Old loans (check only) | பழைய கடன்கள் (சரிபார்ப்பு மட்டும்) |
| `tpl.03` | Returns (locked) | திருப்பங்கள் (பூட்டப்பட்டது) |
| `tpl.04` | Germination tests (adds records) | முளைப்புச் சோதனைகள் (பதிவு சேரும்) |
| `tpl.05` | Farmer requests (adds records) | விவசாயி கோரிக்கைகள் (பதிவு சேரும்) |
| `tpl.06` | Seed lost (reduces stock) | விதை இழப்பு (இருப்பு குறையும்) |
| `tpl.07` | Grow-out records (check only) | மறுஉற்பத்திப் பதிவுகள் (சரிபார்ப்பு மட்டும்) |
| `tpl.08` | Past summaries (compare only) | பழைய சுருக்கங்கள் (ஒப்பீடு மட்டும்) |
| `reports.import_help` | Choose the kind of record, pick a CSV or Excel file, check it, then import. A file with any mistake is not imported at all. | பதிவு வகையைத் தேர்வு செய்து, CSV அல்லது Excel கோப்பைச் சேர்த்து, சரிபார்த்த பிறகு இறக்குமதி செய்யவும். பிழை உள்ள கோப்பு முழுவதும் இறக்குமதி ஆகாது. |
| `import.has_errors` | Please fix {count} problem(s) first | முதலில் {count} பிழை(களை) சரிசெய்யவும் |
| `import.ready` | {count} row(s) ready to import | {count} வரிசை(கள்) இறக்குமதிக்குத் தயார் |
| `import.review_only` | {count} row(s) checked. This kind of file cannot be imported. | {count} வரிசை(கள்) சரிபார்க்கப்பட்டன. இந்த வகைக் கோப்பை இறக்குமதி செய்ய முடியாது. |
| `import.row` | Row {row} | வரிசை {row} |
| `import.done` | {count} row(s) imported | {count} வரிசை(கள்) இறக்குமதி செய்யப்பட்டன |
| `audit.ok` | Records are consistent ({count} history entries checked) | பதிவுகள் சரியாக உள்ளன ({count} வரலாற்றுப் பதிவுகள் சரிபார்க்கப்பட்டன) |
| `audit.problem` | A problem was found in the records ({count}) | பதிவுகளில் ஒரு சிக்கல் கண்டறியப்பட்டது ({count}) |
| `backup.done` | Backup saved | காப்பு நகல் சேமிக்கப்பட்டது |
| `backup.unencrypted` | The backup file is not encrypted. Keep it somewhere safe. | காப்புக் கோப்பு குறியாக்கம் செய்யப்படவில்லை. பாதுகாப்பாக வைக்கவும். |
| `backup.restore_title` | Go back to a backup | காப்புக்குத் திரும்பு |
| `backup.restore_help` | After you make a backup, these boxes fill in by themselves. | காப்பு எடுத்த பிறகு இந்தப் பெட்டிகள் தானாக நிரம்பும். |
| `backup.confirm_title` | Replace current records? | தற்போதைய பதிவுகளை மாற்றவா? |
| `backup.confirm_text` | Everything recorded after this backup will be replaced. A safety copy of the current records is saved first. | இந்தக் காப்புக்குப் பிறகு பதிவு செய்த அனைத்தும் மாற்றப்படும். தற்போதைய பதிவுகளின் பாதுகாப்பு நகல் முதலில் சேமிக்கப்படும். |
| `backup.confirm_yes` | Yes, replace the records | ஆம், பதிவுகளை மாற்று |
| `backup.verified` | Backup checked and readable | காப்பு சரிபார்க்கப்பட்டது |
| `backup.contents` | Contains {grams} of seed, {loans} loan(s) and {events} history entries. | {grams} விதை, {loans} கடன்(கள்), {events} வரலாற்றுப் பதிவுகள் உள்ளன. |
| `backup.restored` | Backup restored | காப்பு மீட்டெடுக்கப்பட்டது |
| `backup.safety_copy` | Safety copy of the earlier records: | முந்தைய பதிவுகளின் பாதுகாப்பு நகல்: |
| `code.ELIGIBLE` | Ready to issue | வழங்கத் தயார் |
| `code.HOLD_UNTESTED` | On hold: not tested | நிறுத்தம்: சோதிக்கப்படவில்லை |
| `code.QUARANTINED` | Set apart | தனிமைப்படுத்தப்பட்டது |
| `code.DAMAGED` | Damaged | சேதமடைந்தது |
| `code.EXPIRED` | Expired | காலாவதியானது |
| `code.CONSERVATION_ONLY` | Kept for conservation | பாதுகாப்புக்கு மட்டும் |
| `code.UNTESTED` | Not tested | சோதிக்கப்படவில்லை |
| `code.PASSED` | Passed | தேர்ச்சி |
| `code.FAILED` | Failed | தோல்வி |
| `code.STALE` | Test out of date | சோதனை பழையது |
| `code.OPEN` | Open | நிலுவையில் |
| `code.FULFILLED_FULL` | Given in full | முழுமையாக வழங்கப்பட்டது |
| `code.FULFILLED_PARTIAL` | Partly given | பகுதியாக வழங்கப்பட்டது |
| `code.DENIED_SHORTAGE` | Not given: shortage | பற்றாக்குறையால் வழங்கவில்லை |
| `code.CANCELLED` | Cancelled | ரத்து |
| `code.PARTIALLY_SETTLED` | Partly returned | பகுதியாகத் திரும்பியது |
| `code.SETTLED` | Returned in full | முழுமையாகத் திரும்பியது |
| `code.OVERDUE` | Overdue | தவணை கடந்தது |
| `code.WAIVED` | Waived | தள்ளுபடி |
| `code.PHYSICAL_LOSS` | Seed lost (spoiled, pests, spilled) | விதை இழப்பு (கெடுதல், பூச்சி, சிதறல்) |
| `code.REVERSAL_CORRECTION` | Reverse an earlier entry (administrator) | முந்தைய பதிவை மாற்றியமை (நிர்வாகி) |
| `code.idle` | Ready | தயார் |
| `code.in_flight` | Saving… | சேமிக்கிறது… |
| `code.committed` | Saved | சேமிக்கப்பட்டது |
| `code.rejected` | Not saved | சேமிக்கப்படவில்லை |
| `code.ambiguous_pending_reconcile` | Not sure it saved: check below | சேமிக்கப்பட்டதா என உறுதியில்லை: கீழே பார்க்கவும் |
| `code.corrupt_storage_blocked` | Blocked: saved entry unreadable | தடுக்கப்பட்டது: சேமித்த பதிவைப் படிக்க முடியவில்லை |
| `code.viewer` | Viewer | பார்வையாளர் |
| `code.coordinator` | Coordinator | ஒருங்கிணைப்பாளர் |
| `code.administrator` | Administrator | நிர்வாகி |
| `code.system` | System | கணினி |
| `code.VARIETY_CREATED` | New variety added | புதிய வகை சேர்க்கப்பட்டது |
| `code.RECEIPT_POSTED` | Seed received | விதை பெறப்பட்டது |
| `code.QUALITY_TEST_RECORDED` | Germination test recorded | முளைப்புச் சோதனை பதிவு |
| `code.REQUEST_CREATED` | Farmer request saved | விவசாயி கோரிக்கை பதிவு |
| `code.APPLY_ALLOCATION_LAB` | Seed allocation approved | விதைப் பங்கீடு ஒப்புதல் |
| `code.RESERVE_POLICY_VERSIONED` | Reserve rule changed | அவசர இருப்பு விதி மாற்றம் |
| `code.LOAN_STATUS_UPDATED` | Loan updated | கடன் புதுப்பிப்பு |
| `code.REQUEST_STATUS_UPDATED` | Request updated | கோரிக்கை புதுப்பிப்பு |
| `code.SAMBA` | Samba | சம்பா |
| `code.NAVARAI` | Navarai | நவரை |
| `code.KURUVAI` | Kuruvai | குறுவை |
| `code.URGENT` | Urgent | அவசரம் |
| `code.unauthenticated` | Not signed in | உள்நுழையவில்லை |
| `dash.season_on` | Season on {date} | {date} அன்றைய பருவம் |
| `request.updated` | Request updated. | கோரிக்கை மாற்றப்பட்டது. |
| `request.update_failed` | Request could not be changed | கோரிக்கையை மாற்ற முடியவில்லை |
| `col.action` | Action | செயல் |
| `request.reopen` | Reopen | மீண்டும் திற |
| `request.cancel` | Cancel | ரத்து செய் |
| `request.close` | Close | முடி |
| `share.close_partly` | {count} request(s) for this variety got only part of the seed. Press Close beside them in the list above to share this variety again. | இந்த வகைக்கான {count} கோரிக்கை(கள்) பகுதி விதை மட்டுமே பெற்றன. இந்த வகையை மீண்டும் பகிர, மேலே உள்ள பட்டியலில் அவற்றின் அருகே உள்ள 'முடி' பொத்தானை அழுத்தவும். |
| `share.nobody` | Nobody is waiting for this variety. Save a request first, or choose another variety above. | இந்த வகைக்கு யாரும் காத்திருக்கவில்லை. முதலில் ஒரு கோரிக்கையைச் சேமிக்கவும், அல்லது மேலே வேறு வகையைத் தேர்ந்தெடுக்கவும். |
| `lots.received_on` | Date it arrived | வந்த தேதி |
| `lots.best_before` | Best before (optional) | பயன்படுத்த வேண்டிய கடைசி நாள் (விருப்பம்) |
| `lots.best_before_hint` | After this day the seed is no longer given out. | இந்த நாளுக்குப் பிறகு இந்த விதை வழங்கப்படாது. |
| `lots.tested_on` | Test date | சோதனை தேதி |
| `lots.now_ready` | This lot can now be given out. | இந்தத் தொகுப்பை இப்போது வழங்கலாம். |
| `lots.stays_held` | This lot stays on hold. At least {pct}% must sprout in its newest test. | இந்தத் தொகுப்பு நிறுத்தி வைக்கப்படுகிறது. அதன் சமீபத்திய சோதனையில் குறைந்தது {pct}% முளைக்க வேண்டும். |
| `lots.variety_next` | Starting rule: at least {pct}% must sprout, and a test counts for {days} days. Next, an administrator sets its reserve under Planning, step 1. | தொடக்க விதி: குறைந்தது {pct}% முளைக்க வேண்டும்; ஒரு சோதனை {days} நாட்களுக்குச் செல்லும். அடுத்து, நிர்வாகி 'திட்டமிடல்' பகுதியின் படி 1-ல் இதன் அவசர இருப்பு அளவை அமைக்க வேண்டும். |
| `next.reserve` | {count} variety(ies) have no reserve yet. An administrator sets it before the seed can be shared. | {count} வகை(கள்)க்கு இன்னும் அவசர இருப்பு அளவு இல்லை. விதையைப் பகிரும் முன் நிர்வாகி அதை அமைக்க வேண்டும். |
| `next.reserve_action` | Set the reserve | அவசர இருப்பு அளவை அமை |
| `next.partly` | {count} request(s) got only part of the seed. Close them before sharing that variety again. | {count} கோரிக்கை(கள்) பகுதி விதை மட்டுமே பெற்றன. அந்த வகையை மீண்டும் பகிரும் முன் அவற்றை முடிக்கவும். |
| `next.partly_action` | Review requests | கோரிக்கைகளைப் பார் |
| `reserve.saved` | Reserve saved. It is protected from the next suggestion on. | அவசர இருப்பு அளவு சேமிக்கப்பட்டது. அடுத்த பரிந்துரையிலிருந்து அது பாதுகாக்கப்படும். |
| `reserve.save_failed` | Reserve could not be saved | அவசர இருப்பு அளவைச் சேமிக்க முடியவில்லை |
| `reserve.new_amount` | Always keep back (g) | எப்போதும் வைத்திருக்க வேண்டியது (கி) |
| `reserve.now` | Now: {grams}. Only an administrator can change it. | இப்போது: {grams}. நிர்வாகி மட்டுமே இதை மாற்ற முடியும். |
| `reserve.none` | Not set yet. This variety cannot be shared until an administrator sets it. | இன்னும் அமைக்கப்படவில்லை. நிர்வாகி அமைக்கும் வரை இந்த வகையைப் பகிர முடியாது. |
| `reserve.save` | Save the reserve | அவசர இருப்பு அளவைச் சேமி |
| `error.offline` | VithaiGuard is not answering. Check that its window is still open, then try again. | VithaiGuard பதிலளிக்கவில்லை. அதன் சாளரம் திறந்திருக்கிறதா எனப் பார்த்து மீண்டும் முயற்சிக்கவும். |
| `error.validation_error` | Something in the form is missing or not allowed. Check the weights (whole grams, up to 1,000 tonnes) and dates. | படிவத்தில் ஏதோ விடுபட்டுள்ளது அல்லது அனுமதிக்கப்படவில்லை. எடை (முழு கிராம், 1,000 டன் வரை) மற்றும் தேதிகளைச் சரிபார்க்கவும். |
| `error.duplicate_lot_code` | This lot code is already used. Choose another one. | இந்தத் தொகுப்பு குறியீடு ஏற்கனவே பயன்பாட்டில் உள்ளது. வேறொன்றைத் தேர்ந்தெடுக்கவும். |
| `error.duplicate_variety_code` | This variety code is already used. Choose another one. | இந்த வகைக் குறியீடு ஏற்கனவே பயன்பாட்டில் உள்ளது. வேறொன்றைத் தேர்ந்தெடுக்கவும். |
| `error.duplicate_record` | A record with this ID already exists. | இந்த எண்ணுடன் ஒரு பதிவு ஏற்கனவே உள்ளது. |
| `error.not_enough_stock` | There is not that much seed in this lot. | இந்தத் தொகுப்பில் அவ்வளவு விதை இல்லை. |
| `error.insufficient_lot_balance_for_sample` | There is not that much seed in this lot. | இந்தத் தொகுப்பில் அவ்வளவு விதை இல்லை. |
| `error.seed_already_committed` | This seed is set aside for growing or for the reserve, so it cannot be taken off. | இந்த விதை பயிரிட அல்லது அவசர இருப்பிற்காக ஒதுக்கப்பட்டுள்ளது; எனவே கழிக்க முடியாது. |
| `error.unknown_reference` | The chosen variety, lot or season was not found. | தேர்ந்தெடுத்த வகை, தொகுப்பு அல்லது பருவம் கிடைக்கவில்லை. |
| `error.lot_not_found` | This lot was not found. | இந்தத் தொகுப்பு கிடைக்கவில்லை. |
| `error.invalid_reversal` | The correction does not match the entry it should correct. | இந்தத் திருத்தம், திருத்த வேண்டிய பதிவுடன் பொருந்தவில்லை. |
| `error.group_code_short` | The farmer or group code needs at least 2 characters. | விவசாயி அல்லது குழு குறியீட்டில் குறைந்தது 2 எழுத்துகள் தேவை. |
| `error.name_short` | The English name needs at least 2 characters. | ஆங்கிலப் பெயரில் குறைந்தது 2 எழுத்துகள் தேவை. |
| `error.expiry_before_intake` | The best-before date must be after the date the seed arrived. | கடைசி நாள், விதை வந்த தேதிக்குப் பிறகு இருக்க வேண்டும். |
| `error.reason_short` | Please write a longer reason. | காரணத்தைச் சற்று விரிவாக எழுதவும். |
| `error.ledger_rule` | This entry breaks a ledger rule and was not saved. | இந்தப் பதிவு கணக்கு விதியை மீறுகிறது; எனவே சேமிக்கப்படவில்லை. |
| `error.invalid_text` | A code is empty or too long. | ஒரு குறியீடு காலியாக உள்ளது அல்லது மிக நீளமாக உள்ளது. |
| `error.invalid_calendar_date` | This is not a real calendar date. | இது சரியான நாட்காட்டி தேதி அல்ல. |
| `error.future_date_rejected` | The date cannot be later than the date shown at the top of the page. | பக்கத்தின் மேலே காட்டப்படும் தேதிக்குப் பிந்தைய தேதியை உள்ளிட முடியாது. |
| `error.future_test_date` | The date cannot be later than the date shown at the top of the page. | பக்கத்தின் மேலே காட்டப்படும் தேதிக்குப் பிந்தைய தேதியை உள்ளிட முடியாது. |
| `error.test_before_intake` | The test date is before the day this lot arrived. | சோதனை தேதி, இந்தத் தொகுப்பு வந்த நாளுக்கு முன்னதாக உள்ளது. |
| `error.reserve_not_set` | No reserve is set for this variety. An administrator can set it under Planning, step 1. | இந்த வகைக்குக் அவசர இருப்பு அளவு அமைக்கப்படவில்லை. நிர்வாகி 'திட்டமிடல்' பகுதியின் படி 1-ல் அமைக்கலாம். |
| `error.no_quality_rule` | This variety has no approved germination rule yet. | இந்த வகைக்கு இன்னும் முளைப்பு விதி அனுமதிக்கப்படவில்லை. |
| `error.partial_request_open` | A partly filled request for this variety is still open. Close it in the request list, then try again. | இந்த வகைக்குப் பகுதி நிறைவேறிய கோரிக்கை இன்னும் திறந்துள்ளது. கோரிக்கைப் பட்டியலில் அதை முடித்து, மீண்டும் முயற்சிக்கவும். |
| `error.outside_season` | Today's date is outside the active season. | இன்றைய தேதி நடப்புப் பருவத்திற்கு வெளியே உள்ளது. |
| `error.date_before_records` | There are records after this date, so the past view is not available. | இந்தத் தேதிக்குப் பிறகு பதிவுகள் உள்ளன; எனவே பழைய நிலையைக் காட்ட முடியாது. |
| `error.nothing_to_give` | There is no seed to give out, so there is nothing to approve. | வழங்க விதை இல்லை; எனவே அனுமதிக்க எதுவும் இல்லை. |
| `error.season_missing` | The coming seasons are not set up yet. | வரும் பருவங்கள் இன்னும் அமைக்கப்படவில்லை. |
| `error.db_busy` | The records are busy. Please try again in a moment. | பதிவுகள் பயன்பாட்டில் உள்ளன. சிறிது நேரத்தில் மீண்டும் முயற்சிக்கவும். |
| `error.proposal_already_applied` | This suggestion was already approved. | இந்தப் பரிந்துரை ஏற்கனவே அனுமதிக்கப்பட்டது. |
| `error.invalid_launcher_token` | This start code is wrong or was already used. Restart VithaiGuard to get a new one. | இந்தத் தொடக்கக் குறியீடு தவறானது அல்லது ஏற்கனவே பயன்படுத்தப்பட்டது. புதியதைப் பெற VithaiGuard-ஐ மீண்டும் தொடங்கவும். |
| `error.launcher_token_expired` | This start code has expired. Restart VithaiGuard to get a new one. | இந்தத் தொடக்கக் குறியீடு காலாவதியானது. புதியதைப் பெற VithaiGuard-ஐ மீண்டும் தொடங்கவும். |
| `error.invalid_credential` | Wrong PIN or passphrase for this role. | இந்தப் பொறுப்புக்கான PIN அல்லது கடவுச்சொற்றொடர் தவறு. |
| `error.unlock_locked_out` | Too many wrong tries. Wait 5 minutes, then try again. | பல தவறான முயற்சிகள். 5 நிமிடங்கள் காத்திருந்து மீண்டும் முயற்சிக்கவும். |
| `error.credentials_not_initialized` | Set the PIN and passphrase first. | முதலில் PIN மற்றும் கடவுச்சொற்றொடரை அமைக்கவும். |
| `error.credentials_already_configured` | The PIN and passphrase are already set. | PIN மற்றும் கடவுச்சொற்றொடர் ஏற்கனவே அமைக்கப்பட்டுள்ளன. |
| `error.weak_credential` | Choose a longer PIN or passphrase. | இன்னும் நீளமான PIN அல்லது கடவுச்சொற்றொடரைத் தேர்ந்தெடுக்கவும். |
| `error.role_separation_required` | The coordinator PIN and the administrator passphrase must be different. | ஒருங்கிணைப்பாளர் PIN-உம் நிர்வாகி கடவுச்சொற்றொடரும் வேறுபட்டிருக்க வேண்டும். |
| `error.session_expired` | You were signed out after an hour without use. Restart VithaiGuard to sign in again. | ஒரு மணி நேரம் பயன்படுத்தாததால் வெளியேற்றப்பட்டீர்கள். மீண்டும் உள்நுழைய VithaiGuard-ஐ மீண்டும் தொடங்கவும். |
| `error.unauthenticated` | Please sign in first. | முதலில் உள்நுழையவும். |
| `error.forbidden_role` | Your role is not allowed to do this. Change role and try again. | உங்கள் பொறுப்புக்கு இதைச் செய்ய அனுமதி இல்லை. பொறுப்பை மாற்றி மீண்டும் முயற்சிக்கவும். |
| `error.csrf_invalid` | The page is out of date. Reload it and try again. | பக்கம் பழையதாகிவிட்டது. மீண்டும் ஏற்றி முயற்சிக்கவும். |
| `error.import_has_errors` | The file has mistakes, so nothing was imported. | கோப்பில் பிழைகள் உள்ளன; எனவே எதுவும் இறக்குமதி செய்யப்படவில்லை. |
| `error.stale_or_modified_import_preview` | The file or the records changed after the check. Check the file again. | சரிபார்ப்புக்குப் பிறகு கோப்பு அல்லது பதிவுகள் மாறிவிட்டன. கோப்பை மீண்டும் சரிபார்க்கவும். |
| `import.NO_ROWS` | The file has headings but no rows. | கோப்பில் தலைப்புகள் மட்டுமே உள்ளன; வரிசைகள் இல்லை. |
| `import.MISSING_LOT_CODE` | The lot code is empty. | தொகுப்பு குறியீடு காலியாக உள்ளது. |
| `import.LOT_CODE_ALREADY_USED` | This lot code is already in the store. | இந்தத் தொகுப்பு குறியீடு ஏற்கனவே கிடங்கில் உள்ளது. |
| `import.UNKNOWN_LOT` | This lot is not in the store. | இந்தத் தொகுப்பு கிடங்கில் இல்லை. |
| `import.UNKNOWN_VARIETY` | This variety is not in the list. Add it first. | இந்த வகை பட்டியலில் இல்லை. முதலில் சேர்க்கவும். |
| `import.UNKNOWN_SEASON` | This season is not set up. | இந்தப் பருவம் அமைக்கப்படவில்லை. |
| `import.INVALID_LOT_STATUS` | New lots start on hold. A passed germination test makes them ready to give out. | புதிய தொகுப்புகள் முதலில் நிறுத்தி வைக்கப்படும். முளைப்புச் சோதனையில் தேர்ச்சி பெற்றால் வழங்கலாம். |
| `import.INVALID_NUMBER` | The weight is not a plain number. | எடை ஒரு எளிய எண்ணாக இல்லை. |
| `import.QUANTITY_TOO_LARGE` | The weight is too large. | எடை மிக அதிகம். |
| `import.FRACTIONAL_GRAMS_REJECTED` | The weight must come to whole grams. | எடை முழு கிராம்களாக இருக்க வேண்டும். |
| `import.MISSING_QUANTITY` | The weight is empty. | எடை காலியாக உள்ளது. |
| `import.UNSUPPORTED_UNIT` | Use g or kg as the unit. | அலகாக கிராம் அல்லது கிலோ பயன்படுத்தவும். |
| `import.INVALID_DATE` | The date must be a real day written as 2026-12-31. | தேதி 2026-12-31 என்ற வடிவில் சரியான நாளாக இருக்க வேண்டும். |
| `import.INVALID_CALENDAR_DATE` | The date must be a real day written as 2026-12-31. | தேதி 2026-12-31 என்ற வடிவில் சரியான நாளாக இருக்க வேண்டும். |
| `import.FUTURE_DATE` | The date is in the future. | தேதி எதிர்காலத்தில் உள்ளது. |
| `import.FUTURE_DATE_REJECTED` | The date is in the future. | தேதி எதிர்காலத்தில் உள்ளது. |
| `import.TEST_BEFORE_INTAKE` | The test date is before the day this lot arrived. | சோதனை தேதி, இந்தத் தொகுப்பு வந்த நாளுக்கு முன்னதாக உள்ளது. |
| `import.CUMULATIVE_LOSS_EXCEEDS_BALANCE` | The losses add up to more than this lot holds. | இழப்புகளின் கூட்டுத்தொகை இந்தத் தொகுப்பில் உள்ளதை விட அதிகம். |
| `import.DUPLICATE_ROW_DETECTED` | This row repeats an earlier one. | இந்த வரிசை முந்தைய ஒன்றை மீண்டும் கூறுகிறது. |
| `status.ready` | Ready. All records are saved on this computer. | தயார். எல்லாப் பதிவுகளும் இந்தக் கணினியில் சேமிக்கப்படுகின்றன. |
| `lots.empty` | Empty | காலி |
