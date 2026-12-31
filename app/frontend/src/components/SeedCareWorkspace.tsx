import React, { useEffect, useState } from "react";
import { vithaiApi } from "../api/client";
import type { FieldMatchResult, OperationalSnapshot, StorageLot, UserRole, VarietyCard } from "../types/api";
import { ErrorResult, Field, ResultCard, errorText, grams, varietyName, type Translate } from "./ui";

const CONDITIONS = ["FLOOD", "DROUGHT", "SALT", "PEST_DISEASE"];
const EVIDENCE = ["FARMER_EXPERIENCE", "PUBLISHED", "FIELD_TRIAL"];
const EMPTY = {
  contributorCode: "", originPlace: "", durationMinDays: "", durationMaxDays: "",
  growingNote: "", useNote: "", sourceText: "", consentToShare: false, conditions: {} as Record<string, string>,
};

interface Props {
  snapshot: OperationalSnapshot | null;
  role: UserRole;
  csrfToken: string;
  t: Translate;
  onNotify: (msg: string, isErr?: boolean) => void;
}

/** Three problems beside sharing: seed dying in storage, choosing seed for a difficult field, and lost knowledge. */
export const SeedCareWorkspace: React.FC<Props> = ({ snapshot, role, csrfToken, t, onNotify }) => {
  const varieties = snapshot?.varieties ?? [];
  const canWrite = role === "coordinator" || role === "administrator";
  const [lots, setLots] = useState<StorageLot[]>([]);
  const [cards, setCards] = useState<VarietyCard[]>([]);
  const [detailCount, setDetailCount] = useState(0);
  const [wanted, setWanted] = useState<string[]>([]);
  const [maxDays, setMaxDays] = useState("");
  const [match, setMatch] = useState<FieldMatchResult | null>(null);
  const [chosenId, setChosenId] = useState("");
  const [form, setForm] = useState(EMPTY);
  const [formError, setFormError] = useState("");
  const varietyId = chosenId || varieties[0]?.variety_id || "";

  function fillForm(id: string, from: VarietyCard[]) {
    const c = from.find((x) => x.varietyId === id);
    setChosenId(id);
    setFormError("");
    setForm(c ? {
      contributorCode: c.contributorCode, originPlace: c.originPlace, growingNote: c.growingNote, useNote: c.useNote,
      sourceText: c.sourceText, consentToShare: c.consentToShare, conditions: { ...c.conditions },
      durationMinDays: String(c.durationMinDays ?? ""), durationMaxDays: String(c.durationMaxDays ?? ""),
    } : EMPTY);
  }

  async function loadCards() {
    const res = await vithaiApi.getVarietyCards();
    setCards(res.cards);
    setDetailCount(res.detailCount);
    return res.cards;
  }

  const ready = snapshot !== null;
  const firstId = varieties[0]?.variety_id ?? "";
  useEffect(() => {
    if (!ready) return;
    vithaiApi.getStorageCheck().then((r) => setLots(r.lots)).catch((e) => onNotify(errorText(t, e, "Storage check failed"), true));
    loadCards().then((c) => fillForm(firstId, c)).catch((e) => onNotify(errorText(t, e, "Cards failed"), true));
    // Loads once per visit to this screen; `t` changes with the language and must not discard typed text.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready]);

  async function findSeed(e: React.FormEvent) {
    e.preventDefault();
    try {
      setMatch(await vithaiApi.getFieldMatch(wanted, maxDays));
    } catch (err) {
      setMatch(null);
      onNotify(errorText(t, err, "Search failed"), true);
    }
  }

  async function saveCard(e: React.FormEvent) {
    e.preventDefault();
    setFormError("");
    try {
      await vithaiApi.saveVarietyCard(csrfToken, {
        ...form,
        varietyId,
        durationMinDays: form.durationMinDays === "" ? null : Number(form.durationMinDays),
        durationMaxDays: form.durationMaxDays === "" ? null : Number(form.durationMaxDays),
      });
      await loadCards();
      setMatch(null); // the old answer may no longer be true
      onNotify(t("care.card_saved", "Variety card saved."));
    } catch (err) {
      const msg = errorText(t, err, "Card not saved");
      setFormError(msg);
      onNotify(msg, true);
    }
  }

  const set = (patch: Partial<typeof EMPTY>) => setForm((f) => ({ ...f, ...patch }));
  const card = cards.find((c) => c.varietyId === varietyId);
  const needCare = lots.filter((l) => l.actions.length > 0).length;

  return (
    <section id="tab-care" role="tabpanel" aria-label={t("nav.care", "Seed Care & Knowledge")}>
      <div className="card">
        <h2>{t("care.storage_title", "1. Is stored seed still alive?")}</h2>
        <p>{t("care.storage_help", "Reads the sprouting and moisture results you saved and says which lots need care now.")}</p>
        {lots.length > 0 && (
          <p><strong>{needCare === 0 ? t("care.all_fine", "No lot needs care today.") : t("care.need_care", "{count} of {total} lots need care.", { count: needCare, total: lots.length })}</strong></p>
        )}
        <div className="table-scroll">
          <table id="tbl-storage">
            <thead>
              <tr>
                <th>{t("col.lot_code", "Lot")}</th>
                <th>{t("care.col_do", "What to do")}</th>
                <th>{t("forecast.variety", "Seed variety")}</th>
                <th>{t("care.col_sprouted", "Sprouted")}</th>
                <th>{t("care.col_moisture", "Moisture")}</th>
                <th>{t("care.col_retest", "Test again by")}</th>
              </tr>
            </thead>
            <tbody>
              {lots.map((l) => (
                <tr key={l.lotId}>
                  <td>{l.lotCode}</td>
                  <td>
                    {l.actions.length === 0
                      ? <span className="badge badge-eligible">{t("care.fine", "Nothing now")}</span>
                      : l.actions.map((a) => <div key={a}>{t(`care.action.${a}`, a)}</div>)}
                  </td>
                  <td>{varietyName(t, varieties, l.varietyId)}</td>
                  <td>
                    {l.germinationPct === null ? "—" : `${l.germinationPct}%`}
                    {l.previousGerminationPct !== null && <small> ({t("care.before", "before: {pct}%", { pct: l.previousGerminationPct })})</small>}
                  </td>
                  <td>
                    {l.moisturePct === null ? t("care.not_measured", "Not measured") : `${l.moisturePct}%`}
                    {l.moisturePct !== null && l.moistureLimitPct !== null && <small> ({t("care.limit", "limit {pct}%", { pct: l.moistureLimitPct })})</small>}
                  </td>
                  <td>{l.retestBy ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="field-hint">{t("care.limit_source", "Moisture limits are for paddy, from the Indian Minimum Seed Certification Standards, 2013.")}</p>
      </div>

      <div className="card">
        <h2>{t("care.match_title", "2. Which seed suits this field?")}</h2>
        <p>{t("care.match_help", "Tick the problems the field has. Only varieties with a card saved below can be found.")}</p>
        <form id="form-field-match" onSubmit={findSeed} className="form-grid">
          <fieldset className="care-checks">
            <legend className="field-label">{t("care.field_problems", "Problems in the field")}</legend>
            {CONDITIONS.map((c) => (
              <label key={c}>
                <input id={`chk-field-${c}`} type="checkbox" checked={wanted.includes(c)}
                  onChange={(e) => setWanted((w) => e.target.checked ? [...w, c] : w.filter((x) => x !== c))} />{" "}
                {t(`care.condition.${c}`, c)}
              </label>
            ))}
          </fieldset>
          <Field label={t("care.max_days", "Longest crop time that fits (days, optional)")}>
            <input id="inp-match-days" type="number" step="1" min="1" max="400" value={maxDays} onChange={(e) => setMaxDays(e.target.value)} />
          </Field>
          <button id="btn-field-match" className="btn" type="submit" disabled={!ready || wanted.length === 0}>{t("care.find", "Find seed")}</button>
        </form>
        {match && (
          <ResultCard
            tone={match.matches.length > 0 ? "good" : "info"}
            title={match.matches.length > 0 ? t("care.found", "Varieties found: {count}", { count: match.matches.length }) : t("care.none_found", "No saved card fits this field.")}
          >
            <ul>
              {match.matches.map((m) => (
                <li key={m.varietyId}>
                  <strong>{varietyName(t, varieties, m.varietyId)}</strong>{" · "}
                  {m.availableGrams === null ? t("care.no_reserve", "no reserve is set yet, so it cannot be shared") : t("care.available", "{grams} can be shared", { grams: grams(m.availableGrams) })}
                  {Object.entries(m.met).map(([c, ev]) => <div key={c}>{t(`care.condition.${c}`, c)}: {t(`care.evidence.${ev}`, ev)}</div>)}
                  {m.notRecorded.length > 0 && <div>{t("care.not_recorded", "Nothing recorded about: {list}", { list: m.notRecorded.map((c) => t(`care.condition.${c}`, c)).join(", ") })}</div>}
                  <div>{m.durationMinDays === null ? t("care.days_unknown", "Crop time not recorded") : t("care.days", "{min} to {max} days", { min: m.durationMinDays, max: m.durationMaxDays ?? m.durationMinDays })}</div>
                  <div>{t("care.source", "Source")}: {m.sourceText}</div>
                </li>
              ))}
            </ul>
            {match.withoutCard.length > 0 && <p>{t("care.without_card", "Not checked, because no card is saved: {list}", { list: match.withoutCard.map((id) => varietyName(t, varieties, id)).join(", ") })}</p>}
            <p>{t("care.match_note", "This shows what people recorded. It is not a promise of harvest. Try a small plot first.")}</p>
          </ResultCard>
        )}
      </div>

      <div className="card">
        <h2>{t("care.card_title", "3. Save what farmers know about a variety")}</h2>
        <p>{t("care.card_help", "Each save keeps the older version too. This is a record for the seed bank, not a legal registration.")}</p>
        <p><strong>{t("care.cards_count", "Cards saved for {count} of {total} varieties.", { count: cards.length, total: varieties.length })}</strong></p>
        <form id="form-variety-card" onSubmit={saveCard} className="form-grid">
          <Field label={t("forecast.variety", "Seed variety")} hint={card ? t("care.progress", "{done} of {total} details saved", { done: detailCount - card.missing.length, total: detailCount }) : t("care.no_card", "No card yet")}>
            <select id="sel-card-variety" value={varietyId} onChange={(e) => fillForm(e.target.value, cards)}>
              {varieties.map((v) => <option key={v.variety_id} value={v.variety_id}>{v.variety_code} — {varietyName(t, varieties, v.variety_id)}</option>)}
            </select>
          </Field>
          <Field label={t("care.contributor", "Farmer code")} hint={t("care.contributor_hint", "For example FARMER-12. Never a name.")}>
            <input id="inp-card-code" maxLength={40} value={form.contributorCode} onChange={(e) => set({ contributorCode: e.target.value })} />
          </Field>
          <Field label={t("care.place", "Village it came from")}>
            <input id="inp-card-place" maxLength={80} value={form.originPlace} onChange={(e) => set({ originPlace: e.target.value })} />
          </Field>
          <Field label={t("care.days_min", "Shortest crop time (days)")}>
            <input id="inp-card-min" type="number" step="1" min="1" max="400" value={form.durationMinDays} onChange={(e) => set({ durationMinDays: e.target.value })} />
          </Field>
          <Field label={t("care.days_max", "Longest crop time (days)")}>
            <input id="inp-card-max" type="number" step="1" min="1" max="400" value={form.durationMaxDays} onChange={(e) => set({ durationMaxDays: e.target.value })} />
          </Field>
          {CONDITIONS.map((c) => (
            <Field key={c} label={t("care.stands", "Stands up to: {condition}", { condition: t(`care.condition.${c}`, c) })}>
              <select id={`sel-card-${c}`} value={form.conditions[c] ?? ""} onChange={(e) => {
                const next = { ...form.conditions };
                if (e.target.value) next[c] = e.target.value; else delete next[c];
                set({ conditions: next });
              }}>
                <option value="">{t("care.evidence_none", "Not known")}</option>
                {EVIDENCE.map((ev) => <option key={ev} value={ev}>{t(`care.evidence.${ev}`, ev)}</option>)}
              </select>
            </Field>
          ))}
          <Field label={t("care.growing", "How it is grown")}>
            <textarea id="inp-card-growing" rows={3} maxLength={1000} value={form.growingNote} onChange={(e) => set({ growingNote: e.target.value })} />
          </Field>
          <Field label={t("care.uses", "Food, fodder and other uses")}>
            <textarea id="inp-card-uses" rows={3} maxLength={1000} value={form.useNote} onChange={(e) => set({ useNote: e.target.value })} />
          </Field>
          <Field label={t("care.source_label", "Where this knowledge comes from")} hint={t("care.source_hint", "A farmer code, a trial or a printed source. No names or phone numbers.")}>
            <textarea id="inp-card-source" rows={3} maxLength={300} value={form.sourceText} onChange={(e) => set({ sourceText: e.target.value })} />
          </Field>
          <label className="care-consent">
            <input id="chk-card-consent" type="checkbox" checked={form.consentToShare} onChange={(e) => set({ consentToShare: e.target.checked })} />{" "}
            {t("care.consent", "The farmer agreed that this card may be shared outside the seed bank.")}
          </label>
          <button id="btn-save-card" className="btn" type="submit" disabled={!canWrite || !varietyId}>{t("care.save", "Save card")}</button>
        </form>
        {formError && <ErrorResult t={t} message={formError} />}
        <div className="toolbar care-export">
          <a id="btn-export-cards" className="btn btn-secondary" href="/v1/exports/variety-cards.csv">{t("care.export", "Download cards farmers agreed to share (CSV)")}</a>
        </div>
      </div>
    </section>
  );
};
