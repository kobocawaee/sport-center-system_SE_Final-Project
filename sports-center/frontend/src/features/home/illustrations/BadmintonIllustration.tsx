import type { IllustrationProps } from "./types";

/** 羽球場：球場線與羽球。純裝飾。 */
export function BadmintonIllustration({ className }: IllustrationProps) {
  return (
    <svg viewBox="0 0 320 200" aria-hidden="true" focusable="false" className={className}>
      <rect width="320" height="200" className="fill-member-primary" />
      <g className="stroke-white" strokeWidth="4" fill="none">
        <rect x="30" y="28" width="260" height="144" />
        <path d="M160 28v144M30 100h260M30 52h260M30 148h260" />
      </g>
      {/* 羽球 */}
      <g transform="rotate(35 220 70)">
        <circle cx="220" cy="92" r="12" className="fill-member-accent" />
        <path d="M208 84l-14-40h52l-14 40z" className="fill-white" />
        <path d="M208 84l-6-40M220 84v-40M232 84l6-40" className="stroke-foreground" strokeWidth="2" />
      </g>
    </svg>
  );
}
