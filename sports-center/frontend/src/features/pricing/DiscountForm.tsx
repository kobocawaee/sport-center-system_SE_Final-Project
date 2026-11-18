import { useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { ApiError, parseApiError } from "../../shared/errors";
import { statusLabel } from "../../shared/statusLabels";
import { setDiscount, type CategoryDiscountOut } from "./pricingApi";
import { CATEGORIES, serverErrorLine, validateDiscount, type FormLine, type PricingErrors } from "./pricingRules";

type Props = {
  onDone: (row: CategoryDiscountOut) => void;
  onFailed: () => void;
  onUnauthenticated: () => void;
  onCancel: () => void;
};

const IDS = { category: "discount-category", rate: "discount-rate", effective_date: "discount-effective-date" } as const;
const ORDER = ["category", "rate", "effective_date"] as const;

function ErrorLine({ id, text }: { id: string; text?: string }) {
  return text ? <p id={id} className="m-0 text-destructive"><strong>{text}</strong></p> : null;
}

/** 設定身分別折扣：只影響生效日之後建立的交易；生效日不可早於今天，同身分別同生效日再設定會覆寫比例。 */
export default function DiscountForm({ onDone, onFailed, onUnauthenticated, onCancel }: Props) {
  const [v, setV] = useState({ category: "", rate: "", effective_date: "" });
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
    const errs = validateDiscount(v);
    setErrors(errs);
    if (Object.keys(errs).length > 0) return focusFirst(errs);
    setSubmitting(true);
    try {
      const saved = await setDiscount({
        category: v.category as (typeof CATEGORIES)[number], rate: v.rate.trim(), effective_date: v.effective_date,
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
    <form onSubmit={submit} noValidate aria-label="設定身分別折扣" className="mb-4 rounded-md border border-border bg-white p-4">
      <h2 className="m-0 mb-1 text-base font-bold">設定身分別折扣</h2>
      <p className="m-0 mb-3 text-[13px] text-muted-foreground">只影響生效日之後建立的交易，已建立的不變。</p>
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="grid content-start gap-1">
          <Label htmlFor={IDS.category}>身分別</Label>
          <Select value={v.category} onValueChange={(val) => set("category", val)}>
            <SelectTrigger id={IDS.category} className="w-full" aria-invalid={invalid("category")} aria-describedby={described("category")}>
              <SelectValue placeholder="請選擇身分別" />
            </SelectTrigger>
            <SelectContent>
              {CATEGORIES.map((c) => (
                <SelectItem key={c} value={c}>{statusLabel("member_category", c)}</SelectItem>
              ))}
            </SelectContent>
          </Select>
          <ErrorLine id="discount-category-error" text={errors.category} />
        </div>
        <div className="grid content-start gap-1">
          <Label htmlFor={IDS.rate}>折扣比例（0～1）</Label>
          <Input id={IDS.rate} inputMode="decimal" autoComplete="off" value={v.rate} onChange={(e) => set("rate", e.target.value)} aria-invalid={invalid("rate")} aria-describedby={described("rate")} />
          <ErrorLine id="discount-rate-error" text={errors.rate} />
        </div>
        <div className="grid content-start gap-1">
          <Label htmlFor={IDS.effective_date}>生效日</Label>
          <Input id={IDS.effective_date} type="date" value={v.effective_date} onChange={(e) => set("effective_date", e.target.value)} aria-invalid={invalid("effective_date")} aria-describedby={described("effective_date")} />
          <ErrorLine id="discount-effective-date-error" text={errors.effective_date} />
        </div>
      </div>
      {formError && (
        <p ref={formErrorRef} role="alert" tabIndex={-1} className="mt-3 mb-0 text-destructive outline-none">
          <strong>{formError.message}</strong>
          {formError.hint && <span className="block text-[13px] font-normal text-muted-foreground">{formError.hint}</span>}
        </p>
      )}
      <div className="mt-4 flex gap-2">
        <Button type="submit" disabled={submitting}>{submitting ? "處理中…" : "儲存"}</Button>
        <Button type="button" variant="outline" onClick={onCancel}>返回</Button>
      </div>
    </form>
  );
}
