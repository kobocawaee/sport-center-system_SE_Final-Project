import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api } from "../../api/client";
import { ApiError, messageForError, parseApiError } from "../../shared/errors";
import { useAuth } from "../auth/AuthProvider";
import SuspensionSummary from "../violations/SuspensionSummary";
import { useMyViolationSummary } from "../violations/useViolationSummary";
import CategoryApplication from "./CategoryApplication";
import MemberQr from "./MemberQr";
import { mapProfileError, validateProfile, type ProfileErrors } from "./profileForm";
import { MEMBER_ME_KEY, useMemberMe, type MemberMe } from "./useMemberMe";

/** 個人頁（/m/profile）：QR 置頂，其下資料表單（僅電話與 Email 可改）、改密碼連結。 */
export default function ProfilePage() {
  const { logout } = useAuth();
  const { data: member, error, isLoading } = useMemberMe();
  const unauthenticated = error instanceof ApiError && error.code === "UNAUTHENTICATED";

  useEffect(() => {
    if (unauthenticated) void logout().catch(() => undefined); // session 失效：清身分，RequireAuth 導回 /login
  }, [unauthenticated, logout]);

  return (
    <div className="mx-auto flex w-full max-w-md flex-col gap-4">
      <h1 tabIndex={-1} className="m-0 text-display-member">
        個人頁
      </h1>
      {isLoading && <p className="m-0">載入中…</p>}
      {error && !unauthenticated && (
        <p role="alert" className="m-0 text-destructive">
          {messageForError(error as ApiError)}
        </p>
      )}
      {member && <ProfileBody member={member} />}
    </div>
  );
}

/** 常駐顯示違規點數；停權中另顯示「停權中」徽章與「停權至 ‹日期›」。獨立查詢：失敗時個人頁其他內容照常。 */
function ProfileViolationSummary() {
  const { data, error } = useMyViolationSummary();
  if (error) return null; // 摘要載入失敗不干擾個人頁其他功能
  if (!data) return null;
  return (
    <Card role="region" aria-label="違規點數與停權" className="gap-2 p-4">
      <SuspensionSummary summary={data} className="text-base" />
    </Card>
  );
}

function ProfileBody({ member }: { member: MemberMe }) {
  const qc = useQueryClient();
  const [phone, setPhone] = useState(member.phone);
  const [email, setEmail] = useState(member.email);
  const [errors, setErrors] = useState<ProfileErrors & { form?: string }>({});
  const [done, setDone] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setDone(false);
    const local = validateProfile({ phone, email });
    if (local.phone || local.email) {
      setErrors(local);
      setTimeout(() => document.getElementById(local.phone ? "pf-phone" : "pf-email")?.focus(), 0);
      return;
    }
    setErrors({});
    setSubmitting(true);
    try {
      const res = await api.PATCH("/api/v1/members/me", { body: { phone: phone.trim(), email: email.trim() } });
      if (res.error || !res.data) throw parseApiError(res.response.status, res.error);
      qc.setQueryData(MEMBER_ME_KEY, res.data as MemberMe); // 頁首同步更新
      setPhone(res.data.phone);
      setEmail(res.data.email);
      setDone(true);
    } catch (err) {
      const apiErr = err instanceof ApiError ? err : new ApiError("INTERNAL_ERROR", 0);
      const mapped = mapProfileError(apiErr);
      setErrors(mapped);
      const target = mapped.phone ? "pf-phone" : mapped.email ? "pf-email" : null;
      if (target) setTimeout(() => document.getElementById(target)?.focus(), 0);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <>
      <Card role="region" aria-label="會員 QR 卡" className="items-center gap-0 p-6 text-center">
        <div className="max-w-full leading-[0]">
          <MemberQr value={member.member_no} />
        </div>
        <p className="mb-1 mt-3 text-number-xl font-number tracking-wider tabular-nums">{member.member_no}</p>
        <p className="m-0 text-lg font-bold">{member.name}</p>
        <p className="mb-0 mt-2 text-[13px] text-muted-foreground">掃不到時，請口述上方編號。可先調高螢幕亮度。</p>
      </Card>

      <ProfileViolationSummary />

      <CategoryApplication member={member} />

      <Card>
      <form id="profile-form" className="flex flex-col gap-3" onSubmit={submit} noValidate>
        <CardTitle>我的資料</CardTitle>
        <dl className="m-0 grid grid-cols-[auto_1fr] gap-x-4 gap-y-2">
          <dt className="text-muted-foreground">姓名</dt>
          <dd className="m-0 text-right font-medium">{member.name}</dd>
          <dt className="text-muted-foreground">生日</dt>
          <dd className="m-0 text-right font-medium">{member.birth_date}</dd>
        </dl>
        <p className="m-0 text-sm text-muted-foreground">姓名與生日不可自行修改，如需更正請洽櫃檯。</p>
        <div>
          <Label htmlFor="pf-phone" className="mb-1 text-base font-bold">
            電話
          </Label>
          <Input
            id="pf-phone"
            type="tel"
            autoComplete="tel"
            value={phone}
            onChange={(e) => {
              setPhone(e.target.value);
              setDone(false);
            }}
            aria-invalid={errors.phone ? "true" : undefined}
            aria-describedby={errors.phone ? "pf-phone-error" : undefined}
          />
          {errors.phone && (
            <p id="pf-phone-error" className="mb-0 mt-1 text-destructive">
              <strong>{errors.phone}</strong>
            </p>
          )}
        </div>
        <div>
          <Label htmlFor="pf-email" className="mb-1 text-base font-bold">
            Email
          </Label>
          <Input
            id="pf-email"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => {
              setEmail(e.target.value);
              setDone(false);
            }}
            aria-invalid={errors.email ? "true" : undefined}
            aria-describedby={errors.email ? "pf-email-error" : undefined}
          />
          {errors.email && (
            <p id="pf-email-error" className="mb-0 mt-1 text-destructive">
              <strong>{errors.email}</strong>
            </p>
          )}
        </div>
        {errors.form && (
          <p role="alert" className="m-0 text-destructive">
            <strong>{errors.form}</strong>
          </p>
        )}
        {done && (
          <p role="status" className="m-0">
            資料已更新
          </p>
        )}
        <Button type="submit" className="w-full" disabled={submitting}>
          {submitting ? "處理中…" : "儲存"}
        </Button>
      </form>
      </Card>

      <p className="m-0 text-center text-sm">
        <Link to="/change-password" className="text-primary underline">
          修改密碼
        </Link>
      </p>
    </>
  );
}
