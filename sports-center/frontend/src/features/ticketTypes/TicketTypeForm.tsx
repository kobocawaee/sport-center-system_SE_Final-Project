import { useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { ApiError, parseApiError } from "../../shared/errors";
import { statusLabel } from "../../shared/statusLabels";
import {
  createTicketType, updateTicketType, type TicketTypeCreate, type TicketTypeOut, type TicketTypeUpdate, type VenueOut,
} from "./ticketTypeApi";
import {
  TICKET_FIELD_ORDER, TICKET_KINDS, mapTicketServerError, validateTicketType,
  type TicketErrors, type TicketField, type TicketValues,
} from "./ticketTypeRules";

type Props = {
  mode: "create" | "edit";
  ticket?: TicketTypeOut; // edit 時必填
  venues: VenueOut[]; // 入場制場地
  onDone: (saved: TicketTypeOut) => void;
  onFailed: () => void;
  onUnauthenticated: () => void;
  onCancel: () => void;
};

type Line = { message: string; hint?: string };

const FIELD_ID: Record<TicketField, string> = {
  name: "tt-name", venue_id: "tt-venue", kind: "tt-kind", uses: "tt-uses", valid_days: "tt-valid-days", price: "tt-price",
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

/** 新增／編輯票種。只有「計次卡」顯示次數欄；改選其他類型時清空次數、不送出。 */
export default function TicketTypeForm({ mode, ticket, venues, onDone, onFailed, onCancel, onUnauthenticated }: Props) {
  const [v, setV] = useState<TicketValues>({
    name: ticket?.name ?? "", venue_id: ticket ? String(ticket.venue_id) : "", kind: ticket?.kind ?? "",
    uses: ticket?.uses != null ? String(ticket.uses) : "", valid_days: ticket ? String(ticket.valid_days) : "",
    price: ticket ? String(ticket.price) : "",
  });
  const [errors, setErrors] = useState<TicketErrors>({});
  const [formError, setFormError] = useState<Line | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const formErrorRef = useRef<HTMLParagraphElement>(null);

  const set = (k: TicketField, value: string) => setV((p) => ({ ...p, [k]: value }));
  // 場地下拉只列入場制場地；編輯時若原場地已不在清單（例如維修中），仍保留為選項
  const options =
    ticket && !venues.some((x) => x.id === ticket.venue_id)
      ? [...venues, { id: ticket.venue_id, name: ticket.venue_name } as VenueOut]
      : venues;

  function focusFirst(errs: TicketErrors) {
    const first = TICKET_FIELD_ORDER.find((f) => errs[f]);
    if (first) setTimeout(() => document.getElementById(FIELD_ID[first])?.focus(), 0);
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    const errs = validateTicketType(v);
    setErrors(errs);
    if (Object.keys(errs).length > 0) return focusFirst(errs);
    const next = {
      name: v.name.trim(), venue_id: Number(v.venue_id), kind: v.kind as TicketTypeCreate["kind"],
      uses: v.kind === "punch_card" ? Number(v.uses) : null, valid_days: Number(v.valid_days), price: Number(v.price),
    };
    setSubmitting(true);
    try {
      let saved: TicketTypeOut;
      if (mode === "create") {
        const { uses, ...rest } = next;
        saved = await createTicketType(uses === null ? rest : { ...rest, uses });
      } else {
        const body: TicketTypeUpdate = {};
        (Object.keys(next) as (keyof typeof next)[]).forEach((k) => {
          if (next[k] !== ticket![k]) (body as Record<string, unknown>)[k] = next[k];
        });
        if (Object.keys(body).length === 0) return onCancel(); // 沒有變更
        saved = await updateTicketType(ticket!.id, body);
      }
      onDone(saved);
    } catch (err) {
      const apiErr = err instanceof ApiError ? err : parseApiError(0, null);
      if (apiErr.code === "UNAUTHENTICATED") return onUnauthenticated();
      const { form, ...fieldErrs } = mapTicketServerError(apiErr);
      setErrors(fieldErrs);
      setFormError(form ?? null);
      if (form) setTimeout(() => formErrorRef.current?.focus(), 0);
      else focusFirst(fieldErrs);
      onFailed();
    } finally {
      setSubmitting(false);
    }
  }

  const invalid = (f: TicketField) => (errors[f] ? "true" : undefined);
  const described = (f: TicketField) => (errors[f] ? `${FIELD_ID[f]}-error` : undefined);

  return (
    <form
      onSubmit={submit}
      noValidate
      aria-label={mode === "create" ? "新增票種" : "編輯票種"}
      className="mb-4 rounded-md border border-border bg-white p-4"
    >
      <h2 className="m-0 mb-3 text-base font-bold">{mode === "create" ? "新增票種" : `編輯票種：${ticket!.name}`}</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="grid content-start gap-1">
          <Label htmlFor={FIELD_ID.name}>票種名稱</Label>
          <Input id={FIELD_ID.name} value={v.name} autoComplete="off" onChange={(e) => set("name", e.target.value)} aria-invalid={invalid("name")} aria-describedby={described("name")} />
          <ErrorLine id="tt-name-error" e={errors.name} />
        </div>
        <div className="grid content-start gap-1">
          <Label htmlFor={FIELD_ID.venue_id}>適用場地</Label>
          <Select value={v.venue_id} onValueChange={(val) => set("venue_id", val)}>
            <SelectTrigger id={FIELD_ID.venue_id} className="w-full" aria-invalid={invalid("venue_id")} aria-describedby={described("venue_id")}>
              <SelectValue placeholder="請選擇適用場地" />
            </SelectTrigger>
            <SelectContent>
              {options.map((x) => (
                <SelectItem key={x.id} value={String(x.id)}>{x.name}</SelectItem>
              ))}
            </SelectContent>
          </Select>
          <ErrorLine id="tt-venue-error" e={errors.venue_id} />
        </div>
        <div className="grid content-start gap-1">
          <Label htmlFor={FIELD_ID.kind}>票種類型</Label>
          <Select value={v.kind} onValueChange={(val) => setV((p) => ({ ...p, kind: val, uses: val === "punch_card" ? p.uses : "" }))}>
            <SelectTrigger id={FIELD_ID.kind} className="w-full" aria-invalid={invalid("kind")} aria-describedby={described("kind")}>
              <SelectValue placeholder="請選擇票種類型" />
            </SelectTrigger>
            <SelectContent>
              {TICKET_KINDS.map((k) => (
                <SelectItem key={k} value={k}>{statusLabel("ticket_kind", k)}</SelectItem>
              ))}
            </SelectContent>
          </Select>
          <ErrorLine id="tt-kind-error" e={errors.kind} />
        </div>
        {v.kind === "punch_card" && (
          <div className="grid content-start gap-1">
            <Label htmlFor={FIELD_ID.uses}>次數</Label>
            <Input id={FIELD_ID.uses} inputMode="numeric" value={v.uses} autoComplete="off" onChange={(e) => set("uses", e.target.value)} aria-invalid={invalid("uses")} aria-describedby={described("uses")} />
            <ErrorLine id="tt-uses-error" e={errors.uses} />
          </div>
        )}
        <div className="grid content-start gap-1">
          <Label htmlFor={FIELD_ID.valid_days}>有效天數</Label>
          <Input id={FIELD_ID.valid_days} inputMode="numeric" value={v.valid_days} autoComplete="off" onChange={(e) => set("valid_days", e.target.value)} aria-invalid={invalid("valid_days")} aria-describedby={described("valid_days")} />
          <ErrorLine id="tt-valid-days-error" e={errors.valid_days} />
        </div>
        <div className="grid content-start gap-1">
          <Label htmlFor={FIELD_ID.price}>價格（元）</Label>
          <Input id={FIELD_ID.price} inputMode="numeric" value={v.price} autoComplete="off" onChange={(e) => set("price", e.target.value)} aria-invalid={invalid("price")} aria-describedby={described("price")} />
          <ErrorLine id="tt-price-error" e={errors.price} />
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
