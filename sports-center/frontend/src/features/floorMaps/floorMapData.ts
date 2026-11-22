/**
 * 樓層地圖資料（虛構示意配置，非實際建築圖）。畫布 340×436（含底部圖例）；各樓層外框相同，只換內部。
 * 垂直動線核心（電梯、一座樓梯、男女廁、飲水機、入口）在每層同一位置（左下），逃生樓梯在對角（右上）；
 * 這些固定件寫在 FloorMap.tsx，這裡只放每層會變的場地與細分區。
 */
export type FloorId = "3F" | "4F" | "2F" | "B1";

export type Rect = { x: number; y: number; w: number; h: number };

/** 場地內的細分區；lines 為第二行小字，tone=water 用水區淺藍底。 */
export type Part = Rect & { name: string; lines?: string; tone?: "area" | "water"; lanes?: boolean };

/** 場地區塊（白底方塊）。titleAt=top 表示名稱放左上（內有細分區），否則置中。 */
export type Zone = Rect & { name: string; titleAt?: "top"; parts?: Part[] };

export type FloorMapDef = { floor: FloorId; zones: Zone[] };

export const MAP_W = 340;
export const MAP_H = 436;

const bottomRow = (y: number): Part[] => [
  { name: "更衣室", x: 18, y, w: 82, h: 44 },
  { name: "淋浴間", x: 106, y, w: 82, h: 44 },
  { name: "置物櫃", x: 194, y, w: 90, h: 44 },
];

export const FLOOR_MAPS: Record<FloorId, FloorMapDef> = {
  "3F": {
    floor: "3F",
    zones: [
      { name: "羽球場A", x: 12, y: 60, w: 138, h: 106 },
      { name: "羽球場B", x: 158, y: 60, w: 132, h: 106 },
      { name: "桌球室", x: 12, y: 186, w: 278, h: 92 },
    ],
  },
  "4F": {
    floor: "4F",
    zones: [
      { name: "瑜伽教室", x: 12, y: 60, w: 138, h: 218 },
      { name: "飛輪教室", x: 158, y: 60, w: 132, h: 218 },
    ],
  },
  "2F": {
    floor: "2F",
    zones: [
      {
        name: "健身房", x: 12, y: 60, w: 278, h: 218, titleAt: "top",
        parts: [
          { name: "有氧區", lines: "跑步機、飛輪車", x: 18, y: 84, w: 132, h: 86 },
          { name: "重量訓練區", x: 156, y: 84, w: 128, h: 86 },
          { name: "自由重量區", x: 18, y: 176, w: 132, h: 46 },
          { name: "伸展區", x: 156, y: 176, w: 128, h: 46 },
          ...bottomRow(228),
        ],
      },
    ],
  },
  B1: {
    floor: "B1",
    zones: [
      {
        name: "泳池", x: 12, y: 60, w: 278, h: 218, titleAt: "top",
        parts: [
          { name: "標準水道", x: 18, y: 84, w: 266, h: 66, tone: "water", lanes: true },
          { name: "兒童戲水區", x: 18, y: 156, w: 132, h: 66, tone: "water" },
          { name: "救生員座位", x: 156, y: 156, w: 128, h: 66 },
          ...bottomRow(228),
        ],
      },
    ],
  },
};

/** 每層共通、固定位置的設施說明（文字清單用）。 */
export const CORE_NOTES = [
  "入口／電梯出口：左下角",
  "電梯與一座樓梯：左下角入口旁；男、女廁所與飲水機緊鄰電梯",
  "逃生樓梯：右上角",
] as const;

/** 名稱比對：去掉空白後相等；對不到回 undefined。 */
export function matchZone(def: FloorMapDef, name: string | null | undefined): Zone | undefined {
  const n = name?.replace(/\s+/g, "");
  if (!n) return undefined;
  return def.zones.find((z) => z.name === n);
}
