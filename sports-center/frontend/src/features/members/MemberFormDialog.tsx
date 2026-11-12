import { useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError, parseApiError } from "../../shared/errors";
import { normalizeEmail } from "../identity/registerForm";
import { registerMember, updateMember, type MemberOut, type MemberProvisioned, type MemberStaffUpdate } from "./memberApi";
import {
  MEMBER_FIELD_ORDER, mapMemberServerError, validateMember,
  type MemberErrors, type MemberField, type MemberValues,
} from "./memberRules";

type Common = { onCancel: () => void; onCloseAutoFocus: (e: Event) => void; onUnauthenticated: () => void };
type Props =
  | ({ mode: "create"; onDone: (created: MemberProvisioned) => void } & Common)
  | ({ mode: "edit"; member: MemberOut; onDone: (saved: MemberOut) => void } & Common);

const FIELD_ID: Record<MemberField, string> = {
  name: "member-name", birth_date: "member-birth", phone: "member-phone", email: "member-email",
};
const LABEL: Record<MemberField, string> = { name: "姓名", birth_date: "生日", phone: "電話", email: "Email" };

/**
 * 代註冊（create）與編輯（edit）共用的 Dialog 表單。失敗時對話保持開啟、已填內容保留，
 * 焦點移到第一個錯誤欄或對話內的錯誤訊息（EXPERIENCE.md 表單驗證）。編輯只含姓名、生日、電話（不能改 Email 與密碼）。
 */
export default function MemberFormDialog(props: Props) {
  const { mode, onCancel, onCloseAutoFocus } = props;
  const member = props.mode === "edit" ? props.member : undefined;
  const [v, setV] = useState<MemberValues>({
    name: member?.name ?? "", birth_date: member?.birth_date ?? "", phone: member?.phone ?? "", email: member?.email ?? "",
  });
  const [errors, setErrors] = useState<MemberErrors>({});
  const [formError, setFormError] = useState<{ message: string; hint?: string } | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const formErrorRef = useRef<HTMLParagraphElement>(null);

  const fields: MemberField[] = mode === "create" ? MEMBER_FIELD_ORDER : ["name", "birth_date", "phone"];
  const set = (k: MemberField, value: string) => setV((p) => ({ ...p, [k]: value }));

  function focusFirst(errs: MemberErrors) {
    const first = MEMBER_FIELD_ORDER.find((f) => errs[f]);
    if (first) setTimeout(() => document.getElementById(FIELD_ID[first])?.focus(), 0);
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    const errs = validateMember(v, mode);
    setErrors(errs);
    if (Object.keys(errs).length > 0) return focusFirst(errs);
    setSubmitting(true);
    try {
      if (props.mode === "create") {
        props.onDone(
          await registerMember({ name: v.name.trim(), birth_date: v.birth_date.trim(), phone: v.phone.trim(), email: normalizeEmail(v.email) }),
        );
      } else {
        const body: MemberStaffUpdate = {};
        if (v.name.trim() !== member!.name) body.name = v.name.trim();
        if (v.birth_date.trim() !== member!.birth_date) body.birth_date = v.birth_date.trim();
        if (v.phone.trim() !== member!.phone) body.phone = v.phone.trim();
        if (Object.keys(body).length === 0) return onCancel(); // 沒有變更
        props.onDone(await updateMember(member!.id, body));
      }
    } catch (err) {
      const apiErr = err instanceof ApiError ? err : parseApiError(0, null);
      if (apiErr.code === "UNAUTHENTICATED") return props.onUnauthenticated(); // 登入已過期：登出並導回登入頁，不顯示行內錯誤
      const { form, ...fieldErrs } = mapMemberServerError(apiErr);
      setErrors(fieldErrs);
      setFormError(form ?? null);
      if (form) setTimeout(() => formErrorRef.current?.focus(), 0);
      else focusFirst(fieldErrs);
    } finally {
      setSubmitting(false);
    }
  }

  const title = mode === "create" ? "代註冊" : `編輯會員：${member!.name}`;
  return (
    <Dialog open onOpenChange={(open) => !open && !submitting && onCancel()}>
      <DialogContent onCloseAutoFocus={onCloseAutoFocus}>
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>
            {mode === "create" ? "送出後系統會產生初始密碼，只顯示一次。" : "只能修改姓名、生日與電話；Email 與密碼不在此修改。"}
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} noValidate aria-label={title} className="grid gap-4">
          {fields.map((f) => (
            <div key={f} className="grid content-start gap-1">
              <Label htmlFor={FIELD_ID[f]}>{LABEL[f]}</Label>
              <Input
                id={FIELD_ID[f]}
                type={f === "birth_date" ? "date" : f === "phone" ? "tel" : f === "email" ? "email" : "text"}
                value={v[f]}
                autoComplete="off"
                onChange={(e) => set(f, e.target.value)}
                aria-invalid={errors[f] ? "true" : undefined}
                aria-describedby={errors[f] ? `${FIELD_ID[f]}-error` : undefined}
              />
              {errors[f] && (
                <p id={`${FIELD_ID[f]}-error`} className="m-0 text-destructive">
                  <strong>{errors[f]!.message}</strong>
                  {errors[f]!.hint && <span className="block text-[13px] font-normal text-muted-foreground">{errors[f]!.hint}</span>}
                </p>
              )}
            </div>
          ))}
          {formError && (
            <p ref={formErrorRef} role="alert" tabIndex={-1} className="m-0 text-destructive outline-none">
              <strong>{formError.message}</strong>
              {formError.hint && <span className="block text-[13px] font-normal text-muted-foreground">{formError.hint}</span>}
            </p>
          )}
          <DialogFooter>
            <Button type="button" variant="outline" disabled={submitting} onClick={onCancel}>返回</Button>
            <Button type="submit" disabled={submitting}>
              {submitting ? "處理中…" : mode === "create" ? "註冊" : "儲存"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
