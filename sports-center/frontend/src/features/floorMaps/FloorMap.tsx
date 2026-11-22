import { useId, type Ref } from "react";
import { cn } from "@/lib/utils";
import { CORE_NOTES, FLOOR_MAPS, MAP_H, MAP_W, matchZone, type FloorId, type Part, type Zone } from "./floorMapData";

/**
 * 樓層地圖（共用）：手寫 SVG 示意圖，配置為虛構。顏色只用色票類別（橘＝外框、藍＝設施圖示與水區、灰＝細分區、萊姆＝目前選擇）。
 * 圖本身 role="img"；同樣的資訊另有「這層有什麼」文字清單，地圖不是唯一來源。
 */
type Props = { floor: FloorId; highlight?: string | null; className?: string; sectionRef?: Ref<HTMLElement> };

const ICON = 26;
// viewBox 內字級；手機約 360px 寬時圖縮到 0.87 倍，16 → 實際約 14px（320px 寬約 12.5px，可接受）
const TEXT = 16;

type IconKind = "elevator" | "male" | "female" | "water";

/** 設施圖示：藍底圓角方塊＋白色符號；所有樓層、圖例都用同一個元件，畫法一致。 */
function FacilityIcon({ kind, x, y }: { kind: IconKind; x: number; y: number }) {
  return (
    <g transform={`translate(${x} ${y})`}>
      <rect width={ICON} height={ICON} rx={6} className="fill-info-on-tint" />
      {kind === "elevator" && <path d="M13 5l6 7H7zM13 21l6-7H7z" className="fill-white" />}
      {kind === "water" && <path d="M13 4c5 6 7 9 7 12a7 7 0 0 1-14 0c0-3 2-6 7-12z" className="fill-white" />}
      {(kind === "male" || kind === "female") && (
        <text x={13} y={19} textAnchor="middle" fontSize={16} fontWeight={700} className="fill-white">
          {kind === "male" ? "男" : "女"}
        </text>
      )}
    </g>
  );
}

function Stairs({ x, y, w, h, fill }: { x: number; y: number; w: number; h: number; fill: string }) {
  return <rect x={x} y={y} width={w} height={h} fill={fill} className="stroke-info-on-tint" strokeWidth={2} />;
}

function Arrow({ d, head }: { d: string; head: string }) {
  return <path d={`${d}${head}`} fill="none" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" className="stroke-neutral-on-tint" />;
}

function PartBox({ p }: { p: Part }) {
  const cx = p.x + p.w / 2;
  const cy = p.y + p.h / 2;
  return (
    <g>
      <rect x={p.x} y={p.y} width={p.w} height={p.h} rx={4} className={p.tone === "water" ? "fill-info-tint" : "fill-neutral-tint"} />
      {p.lanes && (
        <path
          d={`M${p.x + 6} ${p.y + 16}H${p.x + p.w - 6}M${p.x + 6} ${p.y + p.h - 16}H${p.x + p.w - 6}`}
          strokeWidth={1.5}
          strokeDasharray="6 4"
          className="stroke-info-on-tint"
        />
      )}
      <text x={cx} y={p.lines ? cy - 6 : cy} textAnchor="middle" dominantBaseline="central" fontSize={TEXT} fontWeight={700} className="fill-foreground">
        {p.name}
      </text>
      {p.lines && (
        <text x={cx} y={cy + 12} textAnchor="middle" dominantBaseline="central" fontSize={TEXT} className="fill-neutral-on-tint">
          {p.lines}
        </text>
      )}
    </g>
  );
}

function ZoneBox({ z, on }: { z: Zone; on: boolean }) {
  return (
    <g data-zone={z.name} data-highlighted={on || undefined}>
      <rect
        x={z.x}
        y={z.y}
        width={z.w}
        height={z.h}
        rx={4}
        strokeWidth={on ? 5 : 2}
        className={cn(on ? "fill-member-accent stroke-foreground" : "fill-white stroke-neutral-on-tint")}
      />
      {z.parts?.map((p) => <PartBox key={p.name} p={p} />)}
      {z.titleAt === "top" ? (
        <text x={z.x + 8} y={z.y + 18} fontSize={18} fontWeight={800} className="fill-foreground">{z.name}</text>
      ) : (
        <text x={z.x + z.w / 2} y={z.y + z.h / 2} textAnchor="middle" dominantBaseline="central" fontSize={18} fontWeight={800} className="fill-foreground">
          {z.name}
        </text>
      )}
      {on && (
        <g>
          <rect x={z.x + z.w - 82} y={z.y + 1} width={76} height={22} rx={11} className="fill-foreground" />
          <text x={z.x + z.w - 44} y={z.y + 12} textAnchor="middle" dominantBaseline="central" fontSize={TEXT} fontWeight={700} className="fill-white">
            目前選擇
          </text>
        </g>
      )}
    </g>
  );
}

function ariaLabelOf(floor: FloorId, zones: Zone[], on?: Zone) {
  const names = zones.map((z) => z.name).join("、");
  return `${floor} 樓層示意圖：${names}；入口與電梯在左下角，逃生樓梯在右上角${on ? `；目前選擇：${on.name}` : ""}`;
}

export function FloorMap({ floor, highlight, className, sectionRef }: Props) {
  const def = FLOOR_MAPS[floor];
  const on = matchZone(def, highlight);
  const pid = `stairs-${useId().replace(/[^a-zA-Z0-9]/g, "")}`;
  const stripes = `url(#${pid})`;
  const label = ariaLabelOf(floor, def.zones, on);

  return (
    <section ref={sectionRef} aria-label={`${floor} 樓層圖`} className={cn("rounded-2xl border border-border bg-white p-4", className)}>
      <h2 className="mb-2 mt-0 text-lg font-bold">{floor} 樓層圖<span className="ml-2 text-sm font-normal text-ink-muted">（示意，非實際配置）</span></h2>
      <svg viewBox={`0 0 ${MAP_W} ${MAP_H}`} role="img" aria-label={label} className="mx-auto block h-auto w-full max-w-sm">
        <defs>
          <pattern id={pid} width={8} height={8} patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <rect width={8} height={8} className="fill-white" />
            <path d="M0 0v8" strokeWidth={3} className="stroke-info-on-tint" />
          </pattern>
        </defs>

        {/* 外框、樓層編號 */}
        <rect x={3} y={3} width={MAP_W - 6} height={354} className="fill-member-background stroke-member-primary" strokeWidth={6} />
        <text x={14} y={44} fontSize={32} fontWeight={800} className="fill-member-primary">{floor}</text>

        {/* 場地 */}
        {def.zones.map((z) => <ZoneBox key={z.name} z={z} on={z === on} />)}

        {/* 走道動線 */}
        <Arrow d="M315 272V128" head="M310 134l5-6 5 6" />
        <Arrow d="M186 322H232" head="M226 317l6 5-6 5" />

        {/* 垂直動線核心（每層同位置）：逃生梯在對角 */}
        <Stairs x={300} y={60} w={30} h={54} fill={stripes} />
        <FacilityIcon kind="elevator" x={12} y={298} />
        <FacilityIcon kind="male" x={42} y={298} />
        <FacilityIcon kind="female" x={72} y={298} />
        <FacilityIcon kind="water" x={102} y={298} />
        <Stairs x={138} y={296} w={30} h={54} fill={stripes} />

        {/* 入口（外框缺口）與文字 */}
        <rect x={12} y={353} width={118} height={8} className="fill-member-background" />
        <path d="M17 346l6-9 6 9z" className="fill-member-primary" />
        <text x={34} y={341} dominantBaseline="central" fontSize={TEXT} fontWeight={700} className="fill-foreground">入口／電梯口</text>

        {/* 圖例 */}
        <g>
          <FacilityIcon kind="elevator" x={12} y={372} />
          <text x={44} y={385} dominantBaseline="central" fontSize={TEXT} className="fill-foreground">電梯</text>
          <FacilityIcon kind="male" x={100} y={372} />
          <text x={132} y={385} dominantBaseline="central" fontSize={TEXT} className="fill-foreground">男廁</text>
          <FacilityIcon kind="female" x={188} y={372} />
          <text x={220} y={385} dominantBaseline="central" fontSize={TEXT} className="fill-foreground">女廁</text>
          <FacilityIcon kind="water" x={12} y={404} />
          <text x={44} y={417} dominantBaseline="central" fontSize={TEXT} className="fill-foreground">飲水機</text>
          <Stairs x={118} y={404} w={26} h={26} fill={stripes} />
          <text x={150} y={417} dominantBaseline="central" fontSize={TEXT} className="fill-foreground">樓梯</text>
          <Arrow d="M200 417H224" head="M219 412l5 5-5 5" />
          <text x={234} y={417} dominantBaseline="central" fontSize={TEXT} className="fill-foreground">動線</text>
        </g>
      </svg>

      <details className="mt-2 text-sm">
        <summary className="min-h-11 cursor-pointer py-2 font-bold outline-none focus-visible:ring-2 focus-visible:ring-ring">這層有什麼</summary>
        <ul className="m-0 flex list-disc flex-col gap-1 pl-5">
          {def.zones.map((z) => (
            <li key={z.name}>
              {z.name}
              {z === on && <strong>（目前選擇）</strong>}
              {z.parts && `：${z.parts.map((p) => (p.lines ? `${p.name}（${p.lines}）` : p.name)).join("、")}`}
            </li>
          ))}
          {CORE_NOTES.map((n) => <li key={n}>{n}</li>)}
        </ul>
      </details>
    </section>
  );
}
