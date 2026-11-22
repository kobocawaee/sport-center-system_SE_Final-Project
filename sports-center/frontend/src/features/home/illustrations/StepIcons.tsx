import type { IllustrationProps } from "./types";

const base = { viewBox: "0 0 64 64", "aria-hidden": true, focusable: "false" } as const;

/** 步驟 1：註冊（人像＋加號）。純裝飾。 */
export function StepRegisterIcon({ className }: IllustrationProps) {
  return (
    <svg {...base} className={className}>
      <circle cx="32" cy="32" r="30" className="fill-info-tint" />
      <circle cx="28" cy="24" r="8" className="fill-foreground" />
      <path d="M12 50c0-10 7-16 16-16s16 6 16 16z" className="fill-foreground" />
      <circle cx="48" cy="20" r="9" className="fill-member-accent" />
      <path d="M48 15v10M43 20h10" className="stroke-foreground" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}

/** 步驟 2：購票（票券）。純裝飾。 */
export function StepTicketIcon({ className }: IllustrationProps) {
  return (
    <svg {...base} className={className}>
      <circle cx="32" cy="32" r="30" className="fill-info-tint" />
      <path d="M10 22h44v7a4 4 0 0 0 0 8v7H10v-7a4 4 0 0 0 0-8z" className="fill-member-primary" />
      <path d="M40 22v22" className="stroke-white" strokeWidth="3" strokeDasharray="4 4" />
      <circle cx="26" cy="33" r="5" className="fill-member-accent" />
    </svg>
  );
}

/** 步驟 3：出示 QR（方格圖樣）。純裝飾。 */
export function StepQrIcon({ className }: IllustrationProps) {
  return (
    <svg {...base} className={className}>
      <circle cx="32" cy="32" r="30" className="fill-info-tint" />
      <g className="fill-foreground">
        <rect x="16" y="16" width="14" height="14" rx="2" />
        <rect x="34" y="16" width="14" height="14" rx="2" />
        <rect x="16" y="34" width="14" height="14" rx="2" />
        <rect x="35" y="35" width="5" height="5" />
        <rect x="43" y="35" width="5" height="5" />
        <rect x="35" y="43" width="5" height="5" />
        <rect x="43" y="43" width="5" height="5" />
      </g>
      <g className="fill-member-accent">
        <rect x="20" y="20" width="6" height="6" />
        <rect x="38" y="20" width="6" height="6" />
        <rect x="20" y="38" width="6" height="6" />
      </g>
    </svg>
  );
}
