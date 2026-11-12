import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { ApiError, messageForError, parseApiError } from "../../shared/errors";
import { statusLabel } from "../../shared/statusLabels";
import { useAuth } from "../auth/AuthProvider";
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
    <main className="page member-theme profile-page">
      <h1 tabIndex={-1}>個人頁</h1>
      {isLoading && <p>載入中…</p>}
      {error && !unauthenticated && <p role="alert">{messageForError(error as ApiError)}</p>}
      {member && <ProfileBody member={member} />}
    </main>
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
      <section className="qr-card" aria-label="會員 QR 卡">
        <div className="qr-box">
          <MemberQr value={member.member_no} />
        </div>
        <p className="member-no">{member.member_no}</p>
        <p className="member-name">{member.name}</p>
        <p className="qr-hint">掃不到時，請口述上方編號。可先調高螢幕亮度。</p>
      </section>

      <section className="card info-card" aria-label="會員狀態">
        <dl>
          <dt>身分別</dt>
          <dd>{statusLabel("member_category", member.category)}</dd>
        </dl>
      </section>

      <form id="profile-form" className="card form-card" onSubmit={submit} noValidate>
        <h2>我的資料</h2>
        <dl className="readonly-list">
          <dt>姓名</dt>
          <dd>{member.name}</dd>
          <dt>生日</dt>
          <dd>{member.birth_date}</dd>
        </dl>
        <p className="field-help">姓名與生日不可自行修改，如需更正請洽櫃檯。</p>
        <div className="field">
          <label htmlFor="pf-phone">電話</label>
          <input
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
            <p id="pf-phone-error" className="field-error">
              <strong>{errors.phone}</strong>
            </p>
          )}
        </div>
        <div className="field">
          <label htmlFor="pf-email">Email</label>
          <input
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
            <p id="pf-email-error" className="field-error">
              <strong>{errors.email}</strong>
            </p>
          )}
        </div>
        {errors.form && (
          <p role="alert" className="field-error">
            <strong>{errors.form}</strong>
          </p>
        )}
        {done && <p role="status">資料已更新</p>}
        <button type="submit" className="btn-member-primary" disabled={submitting}>
          {submitting ? "處理中…" : "儲存"}
        </button>
      </form>

      <p className="form-foot">
        <Link to="/change-password">修改密碼</Link>
      </p>
    </>
  );
}
