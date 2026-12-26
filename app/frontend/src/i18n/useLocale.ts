import { useCallback, useEffect, useState } from "react";
import { vithaiApi } from "../api/client";

export function interpolateTemplate(
  template: string,
  params?: Record<string, string | number>
): string {
  if (!params) return template;
  return template.replace(/\{(\w+)\}/g, (_, key: string) =>
    params[key] !== undefined ? String(params[key]) : `{${key}}`
  );
}

const LANG_KEY = "vg.lang";

function savedLang(): "en" | "ta" {
  try {
    return window.localStorage.getItem(LANG_KEY) === "ta" ? "ta" : "en";
  } catch {
    return "en"; // private windows may block storage
  }
}

export function useLocale() {
  const [lang, setLang] = useState<"en" | "ta">(savedLang);
  const [dict, setDict] = useState<Record<string, string>>({});

  useEffect(() => {
    document.documentElement.lang = lang;
    try {
      window.localStorage.setItem(LANG_KEY, lang);
    } catch {
      /* the choice then lasts until the page closes */
    }
    vithaiApi
      .getLocale(lang)
      .then((d) => setDict(d))
      .catch(() => {
        /* fallback to key labels if unauthenticated or offline init */
      });
  }, [lang]);

  const t = useCallback(
    (key: string, fallback?: string, params?: Record<string, string | number>) => {
      const raw = dict[key] ?? fallback ?? key;
      return interpolateTemplate(raw, params);
    },
    [dict]
  );

  const toggleLang = useCallback(() => {
    setLang((prev) => (prev === "en" ? "ta" : "en"));
  }, []);

  return { lang, t, toggleLang };
}
