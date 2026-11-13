import { useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { ApiError, parseApiError } from "../../shared/errors";
import { statusLabel } from "../../shared/statusLabels";
import VenueTypeCombobox from "./VenueTypeCombobox";
import { createVenue, updateVenue, type VenueCreate, type VenueOut, type VenueUpdate } from "./venueApi";
import {
  USAGE_MODES, VENUE_FIELD_ORDER, mapVenueServerError, normalizeVenueType, validateVenue,
  type VenueErrors, type VenueField, type VenueValues,
} from "./venueRules";

type Props = {
  mode: "create" | "edit";
  venue?: VenueOut; // edit 時必填
  typeOptions: string[]; // 既有場地類型（由清單去重）
  onDone: (saved: VenueOut) => void;
  onFailed: () => void; // 送出失敗；頁面藉此重新抓清單
  onUnauthenticated: () => void; // 登入已過期：由頁面登出並導回登入頁
  onCancel: () => void;
};

type Line = { message: string; hint?: string };

const FIELD_ID: Record<VenueField, string> = {
  name: "venue-name", venue_type: "venue-type", usage_mode: "venue-usage-mode",
  capacity: "venue-capacity", open_time: "venue-open-time", close_time: "venue-close-time",
};

function ErrorLine({ id, e }: { id: string; e?: Line }) {
  if (!e) return null;
  return (
    <p id={id} className="m-0 text-destructive">
      <strong>{e.message}</strong>
      {e.hint && <span className="block text-[13px] font-normal text-muted-foreground">{e.hint}</span>}
    </p>
  );
}

/** 新增／編輯場地。失敗時不清空已填內容、焦點移到第一個錯誤欄；狀態切換不在此表單（走確認對話）。 */
export default function VenueForm({ mode, venue, typeOptions, onDone, onFailed, onCancel, onUnauthenticated }: Props) {
  const [v, setV] = useState<VenueValues>({
    name: venue?.name ?? "", venue_type: venue?.venue_type ?? "", usage_mode: venue?.usage_mode ?? "",
    capacity: venue ? String(venue.capacity) : "", open_time: venue?.open_time ?? "08:00", close_time: venue?.close_time ?? "22:00",
  });
  const [errors, setErrors] = useState<VenueErrors>({});
  const [formError, setFormError] = useState<Line | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const formErrorRef = useRef<HTMLParagraphElement>(null);

  const set = (k: VenueField, value: string) => setV((p) => ({ ...p, [k]: value }));

  function focusFirst(errs: VenueErrors) {
    const first = VENUE_FIELD_ORDER.find((f) => errs[f]);
    if (first) setTimeout(() => document.getElementById(FIELD_ID[first])?.focus(), 0);
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    const errs = validateVenue(v);
    setErrors(errs);
    if (Object.keys(errs).length > 0) return focusFirst(errs);
    const next = {
      name: v.name.trim(), venue_type: normalizeVenueType(v.venue_type), usage_mode: v.usage_mode as VenueCreate["usage_mode"],
      capacity: Number(v.capacity), open_time: v.open_time, close_time: v.close_time,
    };
    setSubmitting(true);
    try {
      let saved: VenueOut;
      if (mode === "create") {
        saved = await createVenue({ ...next, status: "open" });
      } else {
        const body: VenueUpdate = {};
        (Object.keys(next) as (keyof typeof next)[]).forEach((k) => {
          if (next[k] !== venue![k]) (body as Record<string, unknown>)[k] = next[k];
        });
        if (Object.keys(body).length === 0) return onCancel(); // 沒有變更
        saved = await updateVenue(venue!.id, body);
      }
      onDone(saved);
    } catch (err) {
      const apiErr = err instanceof ApiError ? err : parseApiError(0, null);
      if (apiErr.code === "UNAUTHENTICATED") return onUnauthenticated();
      const { form, ...fieldErrs } = mapVenueServerError(apiErr);
      setErrors(fieldErrs);
      setFormError(form ?? null);
      if (form) setTimeout(() => formErrorRef.current?.focus(), 0);
      else focusFirst(fieldErrs);
      onFailed();
    } finally {
      setSubmitting(false);
    }
  }

  const invalid = (f: VenueField) => (errors[f] ? "true" : undefined);
  const described = (f: VenueField) => (errors[f] ? `${FIELD_ID[f]}-error` : undefined);

  return (
    <form
      onSubmit={submit}
      noValidate
      aria-label={mode === "create" ? "新增場地" : "編輯場地"}
      className="mb-4 rounded-md border border-border bg-white p-4"
    >
      <h2 className="m-0 mb-3 text-base font-bold">{mode === "create" ? "新增場地" : `編輯場地：${venue!.name}`}</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="grid content-start gap-1">
          <Label htmlFor={FIELD_ID.name}>場地名稱</Label>
          <Input id={FIELD_ID.name} value={v.name} autoComplete="off" onChange={(e) => set("name", e.target.value)} aria-invalid={invalid("name")} aria-describedby={described("name")} />
          <ErrorLine id="venue-name-error" e={errors.name} />
        </div>
        <div className="grid content-start gap-1">
          <Label htmlFor={FIELD_ID.venue_type}>場地類型</Label>
          <VenueTypeCombobox
            id={FIELD_ID.venue_type}
            value={v.venue_type}
            options={typeOptions}
            onChange={(val) => set("venue_type", val)}
            invalid={!!errors.venue_type}
            describedBy={described("venue_type")}
          />
          <ErrorLine id="venue-type-error" e={errors.venue_type} />
        </div>
        <div className="grid content-start gap-1">
          <Label htmlFor={FIELD_ID.usage_mode}>使用方式</Label>
          <Select value={v.usage_mode} onValueChange={(val) => set("usage_mode", val)}>
            <SelectTrigger id={FIELD_ID.usage_mode} className="w-full" aria-invalid={invalid("usage_mode")} aria-describedby={described("usage_mode")}>
              <SelectValue placeholder="請選擇使用方式" />
            </SelectTrigger>
            <SelectContent>
              {USAGE_MODES.map((m) => (
                <SelectItem key={m} value={m}>{statusLabel("usage_mode", m)}</SelectItem>
              ))}
            </SelectContent>
          </Select>
          <ErrorLine id="venue-usage-mode-error" e={errors.usage_mode} />
        </div>
        <div className="grid content-start gap-1">
          <Label htmlFor={FIELD_ID.capacity}>容量</Label>
          <Input id={FIELD_ID.capacity} inputMode="numeric" value={v.capacity} autoComplete="off" onChange={(e) => set("capacity", e.target.value)} aria-invalid={invalid("capacity")} aria-describedby={described("capacity")} />
          <ErrorLine id="venue-capacity-error" e={errors.capacity} />
        </div>
        <div className="grid content-start gap-1">
          <Label htmlFor={FIELD_ID.open_time}>開放時間</Label>
          <Input id={FIELD_ID.open_time} type="time" value={v.open_time} onChange={(e) => set("open_time", e.target.value)} aria-invalid={invalid("open_time")} aria-describedby={described("open_time")} />
          <ErrorLine id="venue-open-time-error" e={errors.open_time} />
        </div>
        <div className="grid content-start gap-1">
          <Label htmlFor={FIELD_ID.close_time}>關閉時間</Label>
          <Input id={FIELD_ID.close_time} type="time" value={v.close_time} onChange={(e) => set("close_time", e.target.value)} aria-invalid={invalid("close_time")} aria-describedby={described("close_time")} />
          <ErrorLine id="venue-close-time-error" e={errors.close_time} />
        </div>
      </div>
      {formError && (
        <p ref={formErrorRef} role="alert" tabIndex={-1} className="mt-3 mb-0 text-destructive outline-none">
          <strong>{formError.message}</strong>
          {formError.hint && <span className="block text-[13px] font-normal text-muted-foreground">{formError.hint}</span>}
        </p>
      )}
      <div className="mt-4 flex gap-2">
        <Button type="submit" disabled={submitting}>{submitting ? "處理中…" : mode === "create" ? "新增" : "儲存"}</Button>
        <Button type="button" variant="outline" onClick={onCancel}>返回</Button>
      </div>
    </form>
  );
}
