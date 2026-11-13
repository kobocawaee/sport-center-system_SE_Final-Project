import { useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { ApiError, parseApiError } from "../../shared/errors";
import { ROLE_LABELS, STAFF_ROLES } from "../../shared/roles";
import { PASSWORD_RULE } from "../identity/registerForm";
import { createStaff, updateStaff, type StaffCreate, type StaffOut, type StaffUpdate } from "./staffApi";
import {
  STAFF_FIELD_ORDER, USERNAME_RULE, mapStaffServerError, normalizeUsername, validateStaff,
  type StaffErrors, type StaffField, type StaffValues,
} from "./staffRules";

type Props = {
  mode: "create" | "edit";
  staff?: StaffOut; // edit 時必填
  onDone: (saved: StaffOut) => void;
  onFailed: () => void; // 送出失敗（含伺服器端拒絕）；頁面藉此重新抓清單
  isSelf?: boolean; // 編輯的是自己：降級角色時提醒
  onCancel: () => void;
};

type Line = { message: string; hint?: string };

const FIELD_ID: Record<StaffField, string> = {
  name: "staff-name", role: "staff-role", phone: "staff-phone", username: "staff-username", password: "staff-password",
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

/** 新增／編輯員工。失敗時不清空已填內容、焦點移到第一個錯誤欄；編輯時帳號唯讀、不含密碼（本張不做重設密碼）。 */
export default function StaffForm({ mode, staff, onDone, onFailed, isSelf = false, onCancel }: Props) {
  const [v, setV] = useState<StaffValues>({
    name: staff?.name ?? "", role: staff?.role ?? "", phone: staff?.phone ?? "",
    username: staff?.username ?? "", password: "",
  });
  const [errors, setErrors] = useState<StaffErrors>({});
  const [formError, setFormError] = useState<Line | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const formErrorRef = useRef<HTMLParagraphElement>(null);

  const set = (k: StaffField, value: string) => setV((p) => ({ ...p, [k]: value }));

  function focusFirst(errs: StaffErrors) {
    const first = STAFF_FIELD_ORDER.find((f) => errs[f]);
    if (first) setTimeout(() => document.getElementById(FIELD_ID[first])?.focus(), 0);
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    const errs = validateStaff(v, mode);
    setErrors(errs);
    if (Object.keys(errs).length > 0) return focusFirst(errs);
    setSubmitting(true);
    try {
      let saved: StaffOut;
      if (mode === "create") {
        saved = await createStaff({
          name: v.name.trim(), role: v.role as StaffCreate["role"], phone: v.phone.trim(),
          username: normalizeUsername(v.username), password: v.password,
        });
      } else {
        const body: StaffUpdate = {};
        if (v.name.trim() !== staff!.name) body.name = v.name.trim();
        if (v.phone.trim() !== staff!.phone) body.phone = v.phone.trim();
        if (v.role !== staff!.role) body.role = v.role as StaffCreate["role"];
        if (Object.keys(body).length === 0) return onCancel(); // 沒有變更
        saved = await updateStaff(staff!.id, body);
      }
      onDone(saved);
    } catch (err) {
      const { form, ...fieldErrs } = mapStaffServerError(err instanceof ApiError ? err : parseApiError(0, null));
      setErrors(fieldErrs);
      setFormError(form ?? null);
      if (form) setTimeout(() => formErrorRef.current?.focus(), 0);
      else focusFirst(fieldErrs);
      onFailed();
    } finally {
      setSubmitting(false);
    }
  }

  const demotingSelf = mode === "edit" && isSelf && v.role !== staff!.role;
  const invalid = (f: StaffField) => (errors[f] ? "true" : undefined);
  const described = (f: StaffField, help?: string) => (errors[f] ? `${FIELD_ID[f]}-error` : help);

  return (
    <form
      onSubmit={submit}
      noValidate
      aria-label={mode === "create" ? "新增員工" : "編輯員工"}
      className="mb-4 rounded-md border border-border bg-white p-4"
    >
      <h2 className="m-0 mb-3 text-base font-bold">{mode === "create" ? "新增員工" : `編輯員工：${staff!.name}`}</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="grid content-start gap-1">
          <Label htmlFor={FIELD_ID.name}>姓名</Label>
          <Input id={FIELD_ID.name} value={v.name} autoComplete="off" onChange={(e) => set("name", e.target.value)} aria-invalid={invalid("name")} aria-describedby={described("name")} />
          <ErrorLine id="staff-name-error" e={errors.name} />
        </div>
        <div className="grid content-start gap-1">
          <Label htmlFor={FIELD_ID.role}>角色</Label>
          <Select value={v.role} onValueChange={(val) => set("role", val)}>
            <SelectTrigger id={FIELD_ID.role} className="w-full" aria-invalid={invalid("role")} aria-describedby={described("role")}>
              <SelectValue placeholder="請選擇角色" />
            </SelectTrigger>
            <SelectContent>
              {STAFF_ROLES.map((r) => (
                <SelectItem key={r} value={r}>{ROLE_LABELS[r]}</SelectItem>
              ))}
            </SelectContent>
          </Select>
          <ErrorLine id="staff-role-error" e={errors.role} />
          {demotingSelf && (
            <p id="staff-role-warning" role="status" className="m-0 font-bold text-destructive">
              你正在變更自己的角色：儲存後你會失去目前的權限並被登出。
            </p>
          )}
        </div>
        <div className="grid content-start gap-1">
          <Label htmlFor={FIELD_ID.phone}>電話</Label>
          <Input id={FIELD_ID.phone} type="tel" value={v.phone} autoComplete="off" onChange={(e) => set("phone", e.target.value)} aria-invalid={invalid("phone")} aria-describedby={described("phone")} />
          <ErrorLine id="staff-phone-error" e={errors.phone} />
        </div>
        <div className="grid content-start gap-1">
          <Label htmlFor={FIELD_ID.username}>員工帳號</Label>
          {mode === "create" ? (
            <>
              <Input id={FIELD_ID.username} value={v.username} autoComplete="off" onChange={(e) => set("username", e.target.value)} aria-invalid={invalid("username")} aria-describedby={described("username", "staff-username-help")} />
              <p id="staff-username-help" className="m-0 text-[13px] text-muted-foreground">{USERNAME_RULE}</p>
              <ErrorLine id="staff-username-error" e={errors.username} />
            </>
          ) : (
            <Input id={FIELD_ID.username} value={v.username} readOnly aria-readonly="true" className="bg-muted" />
          )}
        </div>
        {mode === "create" && (
          <div className="grid content-start gap-1">
            <Label htmlFor={FIELD_ID.password}>初始密碼</Label>
            <Input id={FIELD_ID.password} type="password" value={v.password} autoComplete="new-password" onChange={(e) => set("password", e.target.value)} aria-invalid={invalid("password")} aria-describedby={described("password", "staff-password-help")} />
            <p id="staff-password-help" className="m-0 text-[13px] text-muted-foreground">{PASSWORD_RULE}</p>
            <ErrorLine id="staff-password-error" e={errors.password} />
          </div>
        )}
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
