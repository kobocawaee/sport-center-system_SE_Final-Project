import { useRef, useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Logo } from "../member/MemberShell";
import { api } from "../../api/client";
import { ApiError, errorMessage, parseApiError } from "../../shared/errors";
import { useAuth } from "../auth/AuthProvider";
import { useMemberTheme } from "../member/useMemberTheme";
import {
  FIELD_ORDER,
  PASSWORD_RULE,
  mapServerError,
  normalizeEmail,
  validateRegister,
  type FieldErrors,
  type RegisterField,
  type RegisterValues,
} from "./registerForm";

const EMPTY: RegisterValues = { name: "", birth_date: "", phone: "", email: "", password: "" };

export default function RegisterPage() {
  useMemberTheme();
  const { me, login } = useAuth();
  const navigate = useNavigate();
  const [values, setValues] = useState<RegisterValues>(EMPTY);
  const [errors, setErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const refs = useRef<Partial<Record<RegisterField, HTMLInputElement | null>>>({});

  if (me) return <Navigate to="/" replace />;

  function set(field: RegisterField, value: string) {
    setValues((v) => ({ ...v, [field]: value }));
  }

  function fail(next: FieldErrors) {
    setErrors(next);
    // 失敗後焦點移到第一個錯誤欄；已填內容不清空
    const first = FIELD_ORDER.find((f) => next[f]);
    if (first) setTimeout(() => refs.current[first]?.focus(), 0);
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    const local = validateRegister(values);
    if (Object.keys(local).length > 0) return fail(local);
    setErrors({});
    setSubmitting(true);
    const email = normalizeEmail(values.email);
    try {
      const res = await api.POST("/api/v1/members", {
        body: {
          name: values.name.trim(),
          birth_date: values.birth_date,
          phone: values.phone.trim(),
          email,
          password: values.password,
        },
      });
      if (res.error || !res.data) throw parseApiError(res.response.status, res.error);
    } catch (err) {
      const apiErr = err instanceof ApiError ? err : null;
      const mapped = apiErr ? mapServerError(apiErr) : {};
      if (Object.keys(mapped).length > 0) fail(mapped);
      else setFormError(errorMessage(apiErr?.code ?? null));
      setSubmitting(false);
      return;
    }
    // 註冊成功：以同一組帳密登入並進入首頁；登入失敗則請使用者自行登入
    try {
      await login("member", email, values.password);
      navigate("/", { replace: true });
    } catch {
      navigate("/login", { replace: true });
    }
  }

  const field = (
    name: RegisterField,
    label: string,
    props: React.InputHTMLAttributes<HTMLInputElement> & { help?: string },
  ) => {
    const err = errors[name];
    const { help, ...input } = props;
    const describedBy = [help ? `${name}-help` : null, err ? `${name}-error` : null].filter(Boolean).join(" ");
    return (
      <div className="mb-4">
        <Label htmlFor={`reg-${name}`} className="mb-1 text-base font-bold">
          {label}
        </Label>
        <Input
          {...input}
          id={`reg-${name}`}
          ref={(el) => {
            refs.current[name] = el;
          }}
          value={values[name]}
          onChange={(e) => set(name, e.target.value)}
          aria-invalid={err ? "true" : undefined}
          aria-describedby={describedBy || undefined}
        />
        {help && (
          <p id={`${name}-help`} className="mb-0 mt-1 text-sm text-muted-foreground">
            {help}
          </p>
        )}
        {err && (
          <p id={`${name}-error`} className="mb-0 mt-1 text-destructive">
            <strong>{err.message}</strong>
            {err.hint && (
              <span className="block text-sm font-normal text-muted-foreground">
                {err.hint}
                {err.loginLink && (
                  <>
                    {" "}
                    <Link to="/login" className="text-primary underline">
                      前往登入
                    </Link>
                  </>
                )}
              </span>
            )}
          </p>
        )}
      </div>
    );
  };

  return (
    <div className="min-h-screen bg-background text-base leading-relaxed text-foreground">
      <main className="mx-auto flex w-full max-w-md flex-col gap-4 px-4 py-6 sm:px-6">
        <Logo />
        <h1 tabIndex={-1} className="m-0 text-display-member">
          註冊成為會員
        </h1>
        <Card>
          <form className="flex flex-col" onSubmit={submit} noValidate>
            {field("name", "姓名", { type: "text", autoComplete: "name", maxLength: 50 })}
            {field("birth_date", "生日", { type: "date", autoComplete: "bday" })}
            {field("phone", "電話", { type: "tel", autoComplete: "tel", maxLength: 20 })}
            {field("email", "Email", { type: "email", autoComplete: "email", maxLength: 254 })}
            {field("password", "密碼", {
              type: "password",
              autoComplete: "new-password",
              help: PASSWORD_RULE,
            })}
            {formError && (
              <p role="alert" className="mb-4 mt-0 text-destructive">
                <strong>{formError}</strong>
              </p>
            )}
            <Button type="submit" className="w-full" disabled={submitting}>
              {submitting ? "處理中…" : "註冊"}
            </Button>
            <p className="mb-0 mt-4 text-center text-sm text-muted-foreground">
              已經有帳號？
              <Link to="/login" className="text-primary underline">
                登入
              </Link>
            </p>
          </form>
        </Card>
      </main>
    </div>
  );
}
