import React, { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { vithaiApi } from "../api/client";
import type { Translate } from "./ui";

export interface ShareSheetRow {
  id: string;
  group: string;
  asked: number | null;
  given: number;
  percent: number;
}

interface Props {
  t: Translate;
  rows: ShareSheetRow[];
  varietyEn: string;
  varietyTa: string;
  date: string;
  approved: boolean;
}

type Dict = Record<string, string>;

const PRINT_CLASS = "printing-share-sheet";

/**
 * A paper copy of the split for the seed bank's notice board, in Tamil and English together,
 * so farmers can see what each group gets and sign when they collect it.
 */
export const ShareSheet: React.FC<Props> = ({ t, rows, varietyEn, varietyTa, date, approved }) => {
  const [dicts, setDicts] = useState<{ en: Dict; ta: Dict } | null>(null);

  useEffect(() => {
    let alive = true;
    Promise.all([vithaiApi.getLocale("en"), vithaiApi.getLocale("ta")])
      .then(([en, ta]) => alive && setDicts({ en, ta }))
      .catch(() => {
        /* the button stays disabled until both languages are loaded */
      });
    const done = () => document.body.classList.remove(PRINT_CLASS);
    window.addEventListener("afterprint", done);
    return () => {
      alive = false;
      window.removeEventListener("afterprint", done);
      done();
    };
  }, []);

  const both = (key: string) => (dicts ? `${dicts.ta[key] ?? key} / ${dicts.en[key] ?? key}` : "");

  function print() {
    document.body.classList.add(PRINT_CLASS);
    window.print();
  }

  return (
    <>
      <div className="toolbar">
        <button id="btn-print-share-sheet" className="btn btn-secondary" type="button" onClick={print} disabled={!dicts}>
          {t("sheet.print", "Print sheet for farmers")}
        </button>
      </div>
      {dicts &&
        createPortal(
          <div className="share-sheet">
            <h1>{both("sheet.title")}</h1>
            <p>
              <strong>{varietyTa} / {varietyEn}</strong> · {date}
            </p>
            <p className="share-sheet-status">{both(approved ? "sheet.approved" : "sheet.not_approved")}</p>
            <table>
              <thead>
                <tr>
                  <th>{both("col.group_code")}</th>
                  <th>{both("col.requested_g")}</th>
                  <th>{both("share.will_get")}</th>
                  <th>{both("share.met")}</th>
                  <th>{both("sheet.signature")}</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.id}>
                    <td>{r.group}</td>
                    <td>{r.asked === null ? "—" : r.asked.toLocaleString("en-IN")}</td>
                    <td>{r.given.toLocaleString("en-IN")}</td>
                    <td>{r.percent}%</td>
                    <td />
                  </tr>
                ))}
              </tbody>
            </table>
            <p>{both("sheet.note")}</p>
          </div>,
          document.body
        )}
    </>
  );
};
