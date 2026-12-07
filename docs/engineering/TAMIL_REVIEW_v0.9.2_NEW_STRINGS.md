# Tamil strings added in v0.9.2 (dashboard redesign) — expert review needed

These labels were translated by an AI assistant and have **not** been reviewed by a Tamil speaker with agricultural expertise. They are not marked `[VERIFY]` in `ta.json` because the browser tests pin the existing 25 flags; review them together with those 25.

| Key | English | Tamil (draft) |
|---|---|---|
| `dash.platform` | Community Seed Bank Platform | சமூக விதை வங்கித் தளம் |
| `dash.subtitle` | Forecast · Allocate · Conserve · Regenerate | முன்கணிப்பு · ஒதுக்கீடு · பாதுகாப்பு · மறுஉற்பத்தி |
| `dash.offline_title` | Offline mode | இணையமில்லா முறை |
| `dash.offline_sub` | Working locally on this computer | இந்தக் கணினியில் உள்ளூரில் இயங்குகிறது |
| `dash.seed_bank` | Community Seed Bank | சமூக விதை வங்கி |
| `dash.season` | Season | பருவம் |
| `dash.usable_seed` | Total Usable Seed | பயன்படுத்தக்கூடிய மொத்த விதை |
| `dash.of_physical` | of {total} physical | மொத்த இருப்பு {total} இல் |
| `dash.reserve_stock` | Reserve Stock | பாதுகாப்பு இருப்பு |
| `dash.pct_of_usable` | {pct}% of usable seed | பயன்படுத்தக்கூடிய விதையில் {pct}% |
| `dash.open_demand` | Open Demand | நிலுவையிலுள்ள தேவை |
| `dash.requests_count` | {count} open requests | {count} நிலுவைக் கோரிக்கைகள் |
| `dash.shortfall_now` | Shortfall at Current Stock | தற்போதைய இருப்பில் பற்றாக்குறை |
| `dash.shortfall_hint` | Demand minus seed available above the reserve | பாதுகாப்பு இருப்புக்கு மேல் கிடைக்கும் விதையைக் கழித்த தேவை |
| `dash.forecast_title` | Multi-Season Forecast | பல பருவ முன்கணிப்பு |
| `dash.forecast_sub` | Latest shortage simulation (M1): mean closing stock and unmet demand per season | சமீபத்திய பற்றாக்குறை உருவகப்படுத்தல் (M1): ஒவ்வொரு பருவத்தின் சராசரி இறுதி இருப்பும் நிறைவேறாத தேவையும் |
| `dash.no_simulation` | No simulation yet. Run a shortage simulation in Planning & Conservation to see the forecast here. | இன்னும் உருவகப்படுத்தல் இல்லை. முன்கணிப்பை இங்கே காண, திட்டமிடல் மற்றும் பாதுகாப்பு பகுதியில் பற்றாக்குறை உருவகப்படுத்தலை இயக்கவும். |
| `dash.closing_stock` | Mean closing stock | சராசரி இறுதி இருப்பு |
| `dash.unmet` | Mean unmet demand | சராசரி நிறைவேறாத தேவை |
| `dash.season_n` | Season +{n} | பருவம் +{n} |
| `dash.scenarios_title` | Scenario Comparison | சூழ்நிலை ஒப்பீடு |
| `dash.scenarios_sub` | Your last three simulation runs | உங்கள் கடைசி மூன்று உருவகப்படுத்தல்கள் |
| `dash.shortage_risk` | Shortage risk (any season) | பற்றாக்குறை அபாயம் (ஏதேனும் ஒரு பருவத்தில்) |
| `dash.ci95` | 95% interval | 95% இடைவெளி |
| `dash.reserve_title` | Reserve & Allocation Impact | பாதுகாப்பு இருப்பும் ஒதுக்கீட்டுத் தாக்கமும் |
| `dash.reserve_scope` | Planning default variety and season | திட்டமிடலுக்கான இயல்புநிலை ரகமும் பருவமும் |
| `dash.reserve_health` | Reserve Health | இருப்பு நிலை |
| `dash.reserve_target` | Reserve target | இருப்பு இலக்கு |
| `dash.reserve_protected` | Protected now | தற்போது பாதுகாக்கப்பட்டது |
| `dash.allocatable` | Available to allocate | ஒதுக்கக் கிடைப்பது |
| `dash.status_adequate` | Adequate | போதுமானது |
| `dash.status_at_risk` | At risk | அபாயத்தில் |
| `dash.regen_title` | Regeneration Outlook | மறுஉற்பத்தி நிலவரம் |
| `dash.lots_need_test` | Lots awaiting a quality test | தரச் சோதனைக்குக் காத்திருக்கும் தொகுதிகள் |
| `dash.insights_title` | Key Insights | முக்கியக் குறிப்புகள் |
| `dash.insight_reserve_ok` | Reserve is fully protected ({protected} of {target}). | பாதுகாப்பு இருப்பு முழுமையாகப் பாதுகாக்கப்பட்டுள்ளது ({target} இல் {protected}). |
| `dash.insight_reserve_low` | Reserve is short by {gap}. | பாதுகாப்பு இருப்பில் {gap} குறைவு. |
| `dash.insight_shortfall` | Open demand exceeds seed available above the reserve by {gap}. | பாதுகாப்பு இருப்புக்கு மேல் கிடைக்கும் விதையை விட நிலுவைத் தேவை {gap} அதிகம். |
| `dash.insight_no_shortfall` | Current stock above the reserve covers all open demand. | பாதுகாப்பு இருப்புக்கு மேலுள்ள தற்போதைய விதை, நிலுவையிலுள்ள எல்லாத் தேவையையும் ஈடுசெய்கிறது. |
| `dash.insight_held` | Lots held or quarantined (cannot be issued): {count}. | நிறுத்தி வைக்கப்பட்ட அல்லது தனிமைப்படுத்தப்பட்ட தொகுதிகள் (வழங்க இயலாது): {count}. |
| `dash.insight_sim` | Latest simulation: {pct}% chance of a shortage in at least one season. | சமீபத்திய உருவகப்படுத்தல்: குறைந்தது ஒரு பருவத்தில் பற்றாக்குறை ஏற்பட {pct}% வாய்ப்பு. |
