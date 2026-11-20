import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Toast, ToastDescription, ToastProvider, ToastViewport } from "@/components/ui/toast";
import { ApiError, messageForError } from "../../shared/errors";
import { useAuth } from "../auth/AuthProvider";
import {
  PARAM_LABELS, RULE_PARAMS_KEY, effectText, savedText, listRuleParameters, parseInput, rangeText, saveRuleParameter, type RuleParameter,
} from "./ruleParamsApi";

export const NETWORK_FAILED = "連線失敗，請稍後再試";

type Props = { param: RuleParameter; onSaved: (p: RuleParameter) => void; onUnauthenticated: () => void };

/** 單一參數的編輯列：欄位值在失敗後保留，可直接重試（EXPERIENCE Flow 5）。 */
function ParamRow({ param, onSaved, onUnauthenticated }: Props) {
  const [text, setText] = useState(String(param.value));
  const [fieldError, setFieldError] = useState<string | null>(null); // 超出範圍或格式錯誤：欄位標紅
  const [netError, setNetError] = useState<string | null>(null); // 連線失敗等：就地顯示，附關閉
  const [saving, setSaving] = useState(false);
  const label = PARAM_LABELS[param.key] ?? { name: param.key, unit: "" };
  const inputId = `rule-${param.key}`;
  const errId = `${inputId}-error`;
  const hintId = `${inputId}-hint`;

  async function submit(e: FormEvent) {
    e.preventDefault();
    setFieldError(null);
    setNetError(null);
    const n = parseInput(text);
    if (n === null) return setFieldError("請輸入數字");
    setSaving(true);
    try {
      const saved = await saveRuleParameter(param.key, n);
      setText(String(saved.value));
      onSaved(saved);
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.code === "UNAUTHENTICATED") return onUnauthenticated();
        if (err.code === "RULE_PARAMETER_OUT_OF_RANGE" || err.code === "VALIDATION_ERROR") return setFieldError(messageForError(err));
        return setNetError(messageForError(err));
      }
      setNetError(NETWORK_FAILED); // fetch 本身失敗（TypeError）：值保留、可重試
    } finally {
      setSaving(false);
    }
  }

  return (
    <li className="rounded-md border border-border bg-white p-4">
      <form onSubmit={submit} aria-label={`修改${label.name}`} noValidate className="flex flex-col gap-2">
        <Label htmlFor={inputId} className="text-base font-bold">{label.name}</Label>
        <p className="m-0 text-sm text-muted-foreground">{param.description}</p>
        <p className="m-0 text-sm font-medium">生效方式：{effectText(param)}</p>
        <p id={hintId} className="m-0 text-sm">允許範圍：{rangeText(param)}{label.unit && `（單位：${label.unit}）`}</p>
        <div className="flex flex-wrap items-center gap-2">
          <Input
            id={inputId}
            inputMode="decimal"
            value={text}
            onChange={(e) => setText(e.target.value)}
            aria-invalid={fieldError ? true : undefined}
            aria-describedby={fieldError ? `${hintId} ${errId}` : hintId}
            className="w-40"
          />
          <Button type="submit" disabled={saving}>{saving ? "儲存中…" : "儲存"}</Button>
        </div>
        {fieldError && <p id={errId} role="alert" className="m-0 text-destructive"><strong>{fieldError}</strong></p>}
        {netError && (
          <p role="alert" className="m-0 flex flex-wrap items-center gap-2 text-destructive">
            <strong>{netError}</strong>
            <Button type="button" variant="outline" size="sm" onClick={() => setNetError(null)}>關閉</Button>
          </p>
        )}
      </form>
    </li>
  );
}

/** 營運主管的規則參數頁 `/s/rule-params`：每個參數顯示說明與允許範圍，每個參數會標示是只影響之後建立的交易，或立即生效。 */
export default function RuleParamsPage() {
  const qc = useQueryClient();
  const { logout } = useAuth();
  const query = useQuery({ queryKey: RULE_PARAMS_KEY, queryFn: listRuleParameters, retry: false });
  const [toast, setToast] = useState<{ id: number; text: string } | null>(null);
  const seq = useRef(0);
  const h1Ref = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    document.title = "規則參數｜運動中心";
    h1Ref.current?.focus(); // 換頁後焦點移到 h1（EXPERIENCE.md）
  }, []);

  const unauthenticated = query.error instanceof ApiError && query.error.code === "UNAUTHENTICATED";
  useEffect(() => {
    if (unauthenticated) void logout();
  }, [unauthenticated, logout]);

  const onSaved = (saved: RuleParameter) => {
    void qc.invalidateQueries({ queryKey: RULE_PARAMS_KEY });
    setToast({ id: ++seq.current, text: savedText(saved) });
  };
  const onUnauthenticated = () => void logout().catch(() => undefined);

  return (
    <div>
      <h1 ref={h1Ref} tabIndex={-1} className="mb-4 mt-0 text-xl font-bold outline-none">規則參數</h1>
      <p className="m-0 mb-4 text-sm text-muted-foreground">每個參數的生效方式不同：有的只影響之後建立的交易，有的立即生效、既有預約與報名也適用，請見各參數下方的說明。</p>
      {query.isLoading && <p>載入中…</p>}
      {query.error && !unauthenticated && (
        <div role="alert" className="mb-3">
          <p className="m-0 text-destructive"><strong>{messageForError(query.error instanceof ApiError ? query.error : null)}</strong></p>
          <Button variant="outline" className="mt-2" onClick={() => void query.refetch()}>重試</Button>
        </div>
      )}
      {query.data && (
        <ul className="m-0 grid list-none grid-cols-1 gap-3 p-0 lg:grid-cols-2">
          {query.data.map((p) => (
            // key 含 updated_at：存檔後以伺服器值重置欄位
            <ParamRow key={`${p.key}:${p.updated_at}`} param={p} onSaved={onSaved} onUnauthenticated={onUnauthenticated} />
          ))}
        </ul>
      )}
      <ToastProvider label="通知">
        {toast && (
          <Toast key={toast.id} open onOpenChange={(o) => !o && setToast(null)}>
            <ToastDescription>{toast.text}</ToastDescription>
          </Toast>
        )}
        <ToastViewport />
      </ToastProvider>
    </div>
  );
}
