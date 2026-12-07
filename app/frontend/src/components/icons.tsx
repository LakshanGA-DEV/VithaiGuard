import React from "react";

/** Small inline SVG icon set: no icon fonts, images or CDNs, so the UI stays fully offline. */
export type IconName =
  | "logo"
  | "home"
  | "ledger"
  | "loans"
  | "intelligence"
  | "reports"
  | "sprout"
  | "shield"
  | "demand"
  | "warning"
  | "chart"
  | "scale"
  | "gauge"
  | "regen"
  | "bulb"
  | "check"
  | "info"
  | "offline"
  | "bank"
  | "calendar";

const PATHS: Record<IconName, React.ReactNode> = {
  logo: (
    <>
      <path d="M12 21c0-6 0-9 0-12" />
      <path d="M12 12c-4.5 0-7-3-7-7 4.5 0 7 3 7 7z" />
      <path d="M12 9c0-4 2.5-6.5 7-6.5 0 4.5-2.5 6.5-7 6.5z" />
    </>
  ),
  home: <path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z" />,
  ledger: (
    <>
      <path d="M4 5a2 2 0 0 1 2-2h12v18H6a2 2 0 0 1-2-2z" />
      <path d="M8 7h6M8 11h6M8 15h4" />
    </>
  ),
  loans: (
    <>
      <circle cx="6" cy="6" r="2.5" />
      <circle cx="18" cy="6" r="2.5" />
      <circle cx="12" cy="18" r="2.5" />
      <path d="M8 7.5l2.5 8M16 7.5l-2.5 8M8.5 6h7" />
    </>
  ),
  intelligence: <path d="M4 20V10M10 20V4M16 20v-8M22 20H2" />,
  reports: (
    <>
      <path d="M6 3h9l4 4v14H6z" />
      <path d="M9 12h7M9 16h7M9 8h3" />
    </>
  ),
  sprout: (
    <>
      <path d="M12 21v-9" />
      <path d="M12 12C7 12 4 9 4 4c5 0 8 3 8 8z" />
      <path d="M12 14c0-4 3-6.5 8-6.5 0 4-3 6.5-8 6.5z" />
    </>
  ),
  shield: (
    <>
      <path d="M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6z" />
      <path d="M12 8c-2 2-2 6 0 8 2-2 2-6 0-8z" />
    </>
  ),
  demand: (
    <>
      <path d="M12 21v-7" />
      <path d="M12 14c-3.5 0-6-2.5-6-6 3.5 0 6 2.5 6 6zM12 14c0-3.5 2.5-6 6-6 0 3.5-2.5 6-6 6z" />
      <path d="M8 21h8" />
    </>
  ),
  warning: (
    <>
      <path d="M12 3l10 18H2z" />
      <path d="M12 10v5M12 18v.5" />
    </>
  ),
  chart: (
    <>
      <path d="M3 3v18h18" />
      <path d="M7 15l4-4 3 3 5-6" />
    </>
  ),
  scale: (
    <>
      <path d="M12 3v18M6 21h12M4 7h16" />
      <path d="M4 7l-2.5 6a3 3 0 0 0 5 0zM20 7l-2.5 6a3 3 0 0 0 5 0z" />
    </>
  ),
  gauge: (
    <>
      <path d="M4 18a8 8 0 1 1 16 0" />
      <path d="M12 18l4-5" />
    </>
  ),
  regen: (
    <>
      <path d="M12 21v-6" />
      <path d="M12 15c-3 0-5-2-5-5 3 0 5 2 5 5zM12 15c0-3 2-5 5-5 0 3-2 5-5 5z" />
      <path d="M4 8a8 8 0 0 1 14-4M20 4v4h-4" />
    </>
  ),
  bulb: (
    <>
      <path d="M9 18h6M10 21h4" />
      <path d="M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z" />
    </>
  ),
  check: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M8 12.5l2.5 2.5L16 9.5" />
    </>
  ),
  info: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 11v6M12 7.5v.5" />
    </>
  ),
  offline: (
    <>
      <rect x="3" y="4" width="18" height="12" rx="2" />
      <path d="M8 20h8M12 16v4" />
    </>
  ),
  bank: (
    <>
      <path d="M3 9l9-5 9 5" />
      <path d="M5 10v8M9.5 10v8M14.5 10v8M19 10v8M3 20h18" />
    </>
  ),
  calendar: (
    <>
      <rect x="3" y="5" width="18" height="16" rx="2" />
      <path d="M3 10h18M8 3v4M16 3v4" />
    </>
  ),
};

export const Icon: React.FC<{ name: IconName; size?: number; className?: string }> = ({ name, size = 20, className }) => (
  <svg
    className={className}
    width={size}
    height={size}
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth={1.8}
    strokeLinecap="round"
    strokeLinejoin="round"
    aria-hidden="true"
    focusable="false"
  >
    {PATHS[name]}
  </svg>
);

/** Decorative village landscape for the sidebar footer, drawn with shapes only. */
export const VillageArt: React.FC = () => (
  <svg className="village-art" viewBox="0 0 260 150" aria-hidden="true" focusable="false" preserveAspectRatio="xMidYMax slice">
    <defs>
      <linearGradient id="vg-sky" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stopColor="#0a1712" stopOpacity="0" />
        <stop offset="1" stopColor="#0f2a1c" />
      </linearGradient>
      <linearGradient id="vg-field" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stopColor="#1f6b3a" />
        <stop offset="1" stopColor="#0d3320" />
      </linearGradient>
    </defs>
    <rect width="260" height="150" fill="url(#vg-sky)" />
    <path d="M0 92 Q40 70 80 86 T160 80 T260 78 V150 H0z" fill="#123d26" />
    <path d="M0 108 Q60 96 130 104 T260 100 V150 H0z" fill="url(#vg-field)" />
    {[0, 1, 2, 3, 4, 5].map((i) => (
      <path key={i} d={`M0 ${116 + i * 6} Q130 ${110 + i * 6} 260 ${114 + i * 6}`} stroke="#2f8f52" strokeOpacity={0.35} fill="none" />
    ))}
    <g stroke="#0b2216" strokeWidth={3} strokeLinecap="round">
      <path d="M40 104 Q42 80 38 62" fill="none" />
      <path d="M214 100 Q212 78 216 58" fill="none" />
    </g>
    <g fill="#1d5c36">
      <path d="M38 62 q-18 -2 -26 8 q14 -4 26 -8zM38 62 q18 -4 26 6 q-14 -4 -26 -6zM38 62 q-6 -14 -18 -16 q8 8 18 16zM38 62 q8 -14 20 -14 q-10 6 -20 14z" />
      <path d="M216 58 q-18 -2 -26 8 q14 -4 26 -8zM216 58 q18 -4 26 6 q-14 -4 -26 -6zM216 58 q-6 -14 -18 -16 q8 8 18 16zM216 58 q8 -14 20 -14 q-10 6 -20 14z" />
    </g>
    <path d="M118 104 v-16 l18 -12 l18 12 v16z" fill="#6b4a2b" />
    <path d="M112 90 l24 -18 l24 18" fill="#8a6a3a" stroke="#5b3e22" strokeWidth={1.5} />
    <rect x="131" y="92" width="9" height="12" fill="#2a1c10" />
  </svg>
);
