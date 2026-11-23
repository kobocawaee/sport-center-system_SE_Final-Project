/**
 * 訪客首頁的靜態內容（場館、課程、營業資訊、步驟）。
 * 訪客呼叫不到 GET /venues、GET /courses，所以全部寫死在前端；之後要換內容或接 API，只改這個檔與 illustrations/。
 * 課程卡的課程、教練、教室、時段、價格、名額必須與 backend/app/cli/seed.py 的 DEMO_COURSES 一致（名額只寫上限，不寫剩餘）。
 * 其餘為示意文字。
 */
import type { ComponentType } from "react";
import {
  BadmintonIllustration,
  GymIllustration,
  PoolIllustration,
  SpinIllustration,
  StepQrIcon,
  StepRegisterIcon,
  StepTicketIcon,
  StudioIllustration,
  TableTennisIllustration,
  type IllustrationProps,
} from "./illustrations";

type Art = ComponentType<IllustrationProps>;

/** 會員點擊後的目標頁；所需權限讀 routeAccess 的 ROUTE_PERMISSION，不在此另寫。 */
export type MemberHref = "/m/tickets" | "/m/venues" | "/m/courses";

export const HERO = {
  eyebrow: "各場館開放時間不同，詳見場館設施",
  titleLines: ["在家附近運動，", "預約只要一分鐘"],
  intro: "健身房、泳池、羽球場、桌球室與團體課程，線上購票、預約場地、報名課程，到場出示 QR code 就能入場。",
} as const;

export const VENUES_SECTION = {
  id: "venues",
  title: "場館設施",
  sub: "入場制場地買票即可使用；預約制場地需事先線上預約",
} as const;

export const VENUES: { name: string; mode: string; meta: string; desc: string; Art: Art; memberHref: MemberHref; memberCta: string }[] = [
  { name: "健身房", mode: "入場制", meta: "2F｜容納 60 人｜06:00–22:00", desc: "有氧器材、重量訓練區與伸展區，單次票或計次卡皆可入場。", Art: GymIllustration, memberHref: "/m/tickets", memberCta: "購買票券 →" },
  { name: "泳池", mode: "入場制", meta: "B1｜容納 40 人｜06:00–21:00", desc: "標準水道與兒童戲水區，單次票或月票皆可入場。", Art: PoolIllustration, memberHref: "/m/tickets", memberCta: "購買票券 →" },
  { name: "羽球場（A／B）", mode: "預約制", meta: "3F｜2 面球場｜08:00–22:00", desc: "每時段 1 小時，可線上預約、線上付款。", Art: BadmintonIllustration, memberHref: "/m/venues", memberCta: "預約場地 →" },
  { name: "桌球室", mode: "預約制", meta: "3F｜08:00–22:00", desc: "每時段 1 小時，可線上預約、線上付款。", Art: TableTennisIllustration, memberHref: "/m/venues", memberCta: "預約場地 →" },
  { name: "瑜伽教室", mode: "課程", meta: "4F｜容納 20 人｜08:00–22:00", desc: "瑜伽、伸展等團體課程在這裡上課。", Art: StudioIllustration, memberHref: "/m/courses", memberCta: "查看課程 →" },
  { name: "飛輪教室", mode: "課程", meta: "4F｜容納 20 人｜08:00–22:00", desc: "飛輪燃脂等團體課程在這裡上課。", Art: SpinIllustration, memberHref: "/m/courses", memberCta: "查看課程 →" },
];

export const COURSES_SECTION = {
  title: "熱門課程",
  sub: "由專業教練帶領，名額有限，額滿可排候補",
  allLabel: "查看全部課程",
  memberHref: "/m/courses",
  memberCta: "查看課程 →",
} as const;

export const COURSES: {
  kind: string;
  name: string;
  who: string;
  desc: string;
  price: string;
  seats: string;
  featured?: boolean;
  memberHref: MemberHref;
}[] = [
  { kind: "本月推薦", name: "晨間流動瑜伽", who: "王教練｜每週二、四 08:00–09:00｜瑜伽教室｜可單堂報名", desc: "從呼吸與伸展開始，適合初學者。", price: "NT$ 200／堂", seats: "名額 15 人", featured: true, memberHref: "/m/courses" },
  { kind: "核心", name: "皮拉提斯核心訓練", who: "陳教練｜每週六 10:00–11:00｜瑜伽教室｜可單堂報名", desc: "強化核心與姿勢穩定。", price: "NT$ 250／堂", seats: "名額 12 人", memberHref: "/m/courses" },
  { kind: "有氧", name: "有氧舞蹈", who: "陳教練｜每週一、三 19:00–20:00｜瑜伽教室｜可單堂報名", desc: "跟著音樂動起來，輕鬆流汗。", price: "NT$ 180／堂", seats: "名額 20 人", memberHref: "/m/courses" },
  { kind: "飛輪", name: "飛輪燃脂", who: "林教練｜每週一、三 19:30–20:30｜飛輪教室｜可單堂報名", desc: "高強度間歇訓練，搭配音樂節奏。", price: "NT$ 250／堂", seats: "名額 20 人", memberHref: "/m/courses" },
];

export const STEPS_SECTION = { title: "第一次來？三步驟開始", sub: "全部在線上完成，不用到櫃台排隊" } as const;

export const STEPS: { title: string; desc: string; Icon: Art }[] = [
  { title: "註冊會員", desc: "填寫基本資料即可，學生、長者等身分可申請優惠。", Icon: StepRegisterIcon },
  { title: "購票或預約", desc: "買入場票、預約羽球場、桌球室或報名課程，線上付款。", Icon: StepTicketIcon },
  { title: "出示 QR 入場", desc: "到櫃台出示會員 QR code，刷一下就能進場。", Icon: StepQrIcon },
];

export const BUSINESS = {
  title: "營業資訊",
  sub: "各場地開放時間略有不同，以場館設施為準",
  rows: [
    ["營業時間", "各場館開放時間不同，詳見場館設施（農曆除夕休館）"],
    ["地址", "○○市○○區○○路 100 號"],
    ["電話", "(02) 1234-5678"],
    ["交通", "捷運○○站 2 號出口步行 5 分鐘；設有地下停車場"],
  ],
  phone: "(02) 1234-5678",
  address: "○○市○○區○○路 100 號",
} as const;

export const BANNER = {
  title: "準備好動起來了嗎？",
  desc: "註冊會員即可線上購票、預約場地與報名課程。",
  cta: "立即註冊",
} as const;
