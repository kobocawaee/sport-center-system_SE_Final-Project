import type { IllustrationProps } from "./types";

/** 泳池：水道與波紋。純裝飾。 */
export function PoolIllustration({ className }: IllustrationProps) {
  return (
    <svg viewBox="0 0 320 200" aria-hidden="true" focusable="false" className={className}>
      <rect width="320" height="200" className="fill-info-on-tint" />
      <g className="stroke-white" strokeWidth="5" strokeLinecap="round" fill="none" opacity="0.9">
        <path d="M0 40h320M0 100h320M0 160h320" strokeDasharray="20 14" />
      </g>
      <g className="stroke-info-tint" strokeWidth="5" strokeLinecap="round" fill="none">
        <path d="M30 70q15-14 30 0t30 0 30 0 30 0 30 0 30 0 30 0" />
        <path d="M10 130q15-14 30 0t30 0 30 0 30 0 30 0 30 0 30 0" />
      </g>
      <circle cx="250" cy="70" r="14" className="fill-member-accent" />
    </svg>
  );
}
