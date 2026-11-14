import { useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { ApiError, parseApiError } from "../../shared/errors";
import type { VenueOut } from "../venues/venueApi";
import { createPriceRule, type PriceRuleOut } from "./pricingApi";
import { TIME_TYPES, TIME_TYPE_LABEL, serverErrorLine, validatePriceRule, type FormLine, type PricingErrors } from "./pricingRules";

type Props = {
  venues: VenueOut[];
  onDone: (rule: PriceRuleOut) => void;
  onFailed: () => void; // 失敗時頁面重新抓資料
  onUnauthenticated: () => void;
  onCancel: () => void;
};

const IDS = { venue: "rule-venue", time_type: "rule-time-type", price: "rule-price", effective_date: "rule-effective-date" } as const;
const ORDER = ["venue", "time_type", "price", "effective_date"] as const;

function ErrorLine({ id, text }: { id: string; text?: string }) {
  return text ? <p id={id} className="m-0 text-destructive"><strong>{text}</strong></p> : null;
}

/** 新增價格規則（不提供修改；更正價格以新的生效日新增）。失敗時保留已填內容、焦點移到第一個錯誤。 */
export default function PriceRuleForm({ venues, onDone, onFailed, onUnauthenticated, onCancel }: Props) {
  const [v, setV] = useState({ venue: "", time_type: "", price: "", effective_date: "" });
  const [errors, setErrors] = useState<PricingErrors>({});
  const [formError, setFormError] = useState<FormLine | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const formErrorRef = useRef<HTMLParagraphElement>(null);
  const set = (k: keyof typeof v, value: string) => setV((p) => ({ ...p, [k]: value }));

  function focusFirst(errs: PricingErrors) {
    const first = ORDER.find((f) => errs[f]);
    if (first) setTimeout(() => document.getElementById(IDS[first])?.focus(), 0);
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    const errs = validatePriceRule(v);
    setErrors(errs);
    if (Object.keys(errs).length > 0) return focusFirst(errs);
    setSubmitting(true);
    try {
      const saved = await createPriceRule({
        venue_id: Number(v.venue), time_type: v.time_type as "weekday" | "holiday", price: Number(v.price), effective_date: v.effective_date,
      });
      onDone(saved);
    } catch (err) {
      const apiErr = err instanceof ApiError ? err : parseApiError(0, null);
      if (apiErr.code === "UNAUTHENTICATED") return onUnauthenticated();
      setFormError(serverErrorLine(apiErr));
      setTimeout(() => formErrorRef.current?.focus(), 0);
      onFailed();
    } finally {
      setSubmitting(false);
    }
  }

  const invalid = (f: keyof PricingErrors) => (errors[f] ? "true" : undefined);
  const described = (f: keyof typeof IDS) => (errors[f] ? `${IDS[f]}-error` : undefined);

  return (
    <form onSubmit={submit} noValidate aria-label="新增價格規則" className="mb-4 rounded-md border border-border bg-white p-4">
      <h2 className="m-0 mb-1 text-base font-bold">新增價格規則</h2>
      <p className="m-0 mb-3 text-[13px] text-muted-foreground">價格規則新增後不能修改；要更正價格，請以新的生效日再新增一筆。</p>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="grid content-start gap-1">
          <Label htmlFor={IDS.venue}>場地</Label>
          <Select value={v.venue} onValueChange={(val) => set("venue", val)}>
            <SelectTrigger id={IDS.venue} className="w-full" aria-invalid={invalid("venue")} aria-describedby={described("venue")}>
              <SelectValue placeholder="請選擇場地" />
            </SelectTrigger>
            <SelectContent>
              {venues.map((x) => (
                <SelectItem key={x.id} value={String(x.id)}>{x.name}</SelectItem>
              ))}
            </SelectContent>
          </Select>
          <ErrorLine id="rule-venue-error" text={errors.venue} />
        </div>
        <div className="grid content-start gap-1">
          <Label htmlFor={IDS.time_type}>時段類型</Label>
          <Select value={v.time_type} onValueChange={(val) => set("time_type", val)}>
            <SelectTrigger id={IDS.time_type} className="w-full" aria-invalid={invalid("time_type")} aria-describedby={described("time_type")}>
              <SelectValue placeholder="請選擇時段類型" />
            </SelectTrigger>
            <SelectContent>
              {TIME_TYPES.map((t) => (
                <SelectItem key={t} value={t}>{TIME_TYPE_LABEL[t]}</SelectItem>
              ))}
            </SelectContent>
          </Select>
          <ErrorLine id="rule-time-type-error" text={errors.time_type} />
        </div>
        <div className="grid content-start gap-1">
          <Label htmlFor={IDS.price}>每小時價格（元）</Label>
          <Input id={IDS.price} inputMode="numeric" autoComplete="off" value={v.price} onChange={(e) => set("price", e.target.value)} aria-invalid={invalid("price")} aria-describedby={described("price")} />
          <ErrorLine id="rule-price-error" text={errors.price} />
        </div>
        <div className="grid content-start gap-1">
          <Label htmlFor={IDS.effective_date}>生效日</Label>
          <Input id={IDS.effective_date} type="date" value={v.effective_date} onChange={(e) => set("effective_date", e.target.value)} aria-invalid={invalid("effective_date")} aria-describedby={described("effective_date")} />
          <ErrorLine id="rule-effective-date-error" text={errors.effective_date} />
        </div>
      </div>
      {formError && (
        <p ref={formErrorRef} role="alert" tabIndex={-1} className="mt-3 mb-0 text-destructive outline-none">
          <strong>{formError.message}</strong>
          {formError.hint && <span className="block text-[13px] font-normal text-muted-foreground">{formError.hint}</span>}
        </p>
      )}
      <div className="mt-4 flex gap-2">
        <Button type="submit" disabled={submitting}>{submitting ? "處理中…" : "新增"}</Button>
        <Button type="button" variant="outline" onClick={onCancel}>返回</Button>
      </div>
    </form>
  );
}
