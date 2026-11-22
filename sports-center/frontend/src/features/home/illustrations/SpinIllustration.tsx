import type { IllustrationProps } from "./types";

/** 飛輪教室：飛輪車側面。純裝飾。 */
export function SpinIllustration({ className }: IllustrationProps) {
  return (
    <svg viewBox="0 0 320 200" aria-hidden="true" focusable="false" className={className}>
      <rect width="320" height="200" className="fill-foreground" />
      <circle cx="255" cy="50" r="28" className="fill-member-accent" />
      <path d="M60 170h200" className="stroke-white" strokeWidth="8" strokeLinecap="round" />
      {/* 車架與飛輪 */}
      <g className="stroke-white" strokeWidth="8" strokeLinecap="round" fill="none">
        <path d="M110 170l40-70h50M200 100l-10 70M110 150l-24-70h30M200 100V74h24" />
      </g>
      <circle cx="170" cy="140" r="30" className="fill-member-primary" />
      <circle cx="170" cy="140" r="12" className="fill-white" />
    </svg>
  );
}
