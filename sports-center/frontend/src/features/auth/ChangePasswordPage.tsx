import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api } from "../../api/client";
import { ApiError, messageForError, parseApiError } from "../../shared/errors";
import { useAuth } from "./AuthProvider";
import { PASSWORD_RULE, validatePasswordRule } from "../identity/registerForm";

type Errors = { old?: string; next?: string; form?: string };

/** 改密碼（會員與員工共用）。成功後後端已換發本次 session 的新 token，不需重新登入。 */
export default function ChangePasswordPage() {
  const { me, logout } = useAuth();
  const [oldPassword, setOld] = useState("");
  const [newPassword, setNew] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const [done, setDone] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setDone(false);
    const next: Errors = {};
    if (!oldPassword) next.old = "請輸入目前的密碼";
    const rule = validatePasswordRule(newPassword);
    if (rule) next.next = rule;
    if (next.old || next.next) {
      setErrors(next);
      setTimeout(() => document.getElementById(next.old ? "cp-old" : "cp-new")?.focus(), 0);
      return;
    }
    setErrors({});
    setSubmitting(true);
    try {
      const res = await api.POST("/api/v1/auth/change-password", {
        body: { old_password: oldPassword, new_password: newPassword },
      });
      if (res.error) throw parseApiError(res.response.status, res.error);
      setOld("");
      setNew("");
      setDone(true);
    } catch (err) {
      const apiErr = err instanceof ApiError ? err : null;
      if (apiErr?.code === "UNAUTHENTICATED") {
        // session 已過期或被撤銷：清掉身分，RequireAuth 會帶 from 導回 /login
        await logout().catch(() => undefined);
        return;
      }
      const msg = messageForError(apiErr);
      const failed: Errors =
        apiErr?.code === "WRONG_OLD_PASSWORD" ? { old: msg } : apiErr?.code === "WEAK_PASSWORD" ? { next: msg } : { form: msg };
      setErrors(failed);
      const target = failed.old ? "cp-old" : failed.next ? "cp-new" : null;
      if (target) setTimeout(() => document.getElementById(target)?.focus(), 0);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto flex w-full max-w-md flex-col gap-4">
      <h1
        tabIndex={-1}
        className={me?.kind === "staff" ? "m-0 text-xl font-bold outline-none" : "m-0 text-display-member"} // 員工殼沿用員工頁 h1 樣式
      >
        修改密碼
      </h1>
      <Card>
      <form className="flex flex-col" onSubmit={submit} noValidate>
        <div className="mb-4">
          <Label htmlFor="cp-old" className="mb-1 text-base font-bold">
            目前的密碼
          </Label>
          <Input
            id="cp-old"
            type="password"
            autoComplete="current-password"
            value={oldPassword}
            onChange={(e) => setOld(e.target.value)}
            aria-invalid={errors.old ? "true" : undefined}
            aria-describedby={errors.old ? "cp-old-error" : undefined}
          />
          {errors.old && (
            <p id="cp-old-error" className="mb-0 mt-1 text-destructive">
              <strong>{errors.old}</strong>
            </p>
          )}
        </div>
        <div className="mb-4">
          <Label htmlFor="cp-new" className="mb-1 text-base font-bold">
            新密碼
          </Label>
          <Input
            id="cp-new"
            type="password"
            autoComplete="new-password"
            value={newPassword}
            onChange={(e) => setNew(e.target.value)}
            aria-invalid={errors.next ? "true" : undefined}
            aria-describedby={errors.next ? "cp-new-help cp-new-error" : "cp-new-help"}
          />
          <p id="cp-new-help" className="mb-0 mt-1 text-sm text-muted-foreground">
            {PASSWORD_RULE}
          </p>
          {errors.next && (
            <p id="cp-new-error" className="mb-0 mt-1 text-destructive">
              <strong>{errors.next}</strong>
            </p>
          )}
        </div>
        {errors.form && (
          <p role="alert" className="mb-4 mt-0 text-destructive">
            <strong>{errors.form}</strong>
          </p>
        )}
        {done && (
          <p role="status" className="mb-4 mt-0">
            密碼已更新
          </p>
        )}
        <Button type="submit" className="w-full" disabled={submitting}>
          {submitting ? "處理中…" : "更新密碼"}
        </Button>
        <p className="mb-0 mt-4 text-center text-sm">
          <Link to="/" className="text-primary underline">
            回首頁
          </Link>
        </p>
      </form>
      </Card>
    </div>
  );
}
