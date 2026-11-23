import type { IllustrationProps } from "./types";

/** 健身房：啞鈴。純裝飾。 */
export function GymIllustration({ className }: IllustrationProps) {
  return (
    <svg viewBox="0 0 320 200" aria-hidden="true" focusable="false" className={className}>
      <rect width="320" height="200" className="fill-brand" />
      <circle cx="260" cy="48" r="30" className="fill-member-accent" />
      <rect x="0" y="150" width="320" height="50" className="fill-foreground" opacity="0.18" />
      <g transform="rotate(-18 160 100)">
        <rect x="108" y="92" width="104" height="16" rx="8" className="fill-white" />
        <rect x="80" y="62" width="28" height="76" rx="8" className="fill-member-accent" />
        <rect x="56" y="76" width="24" height="48" rx="8" className="fill-white" />
        <rect x="212" y="62" width="28" height="76" rx="8" className="fill-member-accent" />
        <rect x="240" y="76" width="24" height="48" rx="8" className="fill-white" />
      </g>
    </svg>
  );
}
