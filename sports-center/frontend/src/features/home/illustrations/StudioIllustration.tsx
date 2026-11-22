import type { IllustrationProps } from "./types";

/** 瑜伽教室：瑜伽墊與伸展人形。純裝飾。 */
export function StudioIllustration({ className }: IllustrationProps) {
  return (
    <svg viewBox="0 0 320 200" aria-hidden="true" focusable="false" className={className}>
      <rect width="320" height="200" className="fill-foreground" />
      <circle cx="255" cy="50" r="28" className="fill-member-accent" />
      <rect x="40" y="150" width="240" height="18" rx="9" className="fill-brand" />
      <g className="fill-white">
        <circle cx="160" cy="52" r="14" />
        <path d="M150 70h20l24-26 10 8-30 38v26l24 28-10 8-28-26-28 26-10-8 24-28v-26l-30-38 10-8z" />
      </g>
    </svg>
  );
}
