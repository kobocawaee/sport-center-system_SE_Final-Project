import { useQueryClient } from "@tanstack/react-query";
import { useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError, messageForError, parseApiError, suggestionForError } from "../../shared/errors";
import { statusLabel } from "../../shared/statusLabels";
import { applicableCategories, validateCertificateFile } from "./applicationForm";
import { MEMBER_ME_KEY, type LatestApplication, type MemberMe } from "./useMemberMe";

const STATUS_VARIANT: Record<string, "success" | "warning" | "danger"> = {
  pending: "warning",
  approved: "success",
  rejected: "danger",
};

/** 上傳申請：multipart 以 fetch 送出（openapi-fetch 不處理 FormData 本文）。成功回新申請，失敗拋 ApiError。 */
async function submitApplication(category: string, file: File): Promise<LatestApplication> {
  const body = new FormData();
  body.append("category", category);
  body.append("file", file);
  const res = await fetch("/api/v1/category-applications", { method: "POST", body, credentials: "include" });
  const json: unknown = await res.json().catch(() => null);
  if (!res.ok) throw parseApiError(res.status, json);
  return json as LatestApplication;
}

/** 個人頁的「身分別與申請」區塊：目前身分別、最近一筆申請的狀態與駁回原因、申請表單。 */
export default function CategoryApplication({ member }: { member: MemberMe }) {
  const qc = useQueryClient();
  const latest = member.latest_application;
  const pending = latest?.status === "pending";
  const options = applicableCategories(member.category);
  const [category, setCategory] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<{ field?: "category" | "file"; message: string; hint?: string | null } | null>(null);
  const [uploading, setUploading] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!category) {
      setError({ field: "category", message: "請選擇要申請的身分別" });
      return;
    }
    const fileError = validateCertificateFile(file);
    if (fileError) {
      setError({ field: "file", message: fileError });
      return;
    }
    setError(null);
    setUploading(true);
    try {
      const created = await submitApplication(category, file as File);
      qc.setQueryData<MemberMe>(MEMBER_ME_KEY, (old) => (old ? { ...old, latest_application: created } : old));
      setCategory("");
      setFile(null);
      if (fileRef.current) fileRef.current.value = "";
    } catch (err) {
      const apiErr = err instanceof ApiError ? err : new ApiError("INTERNAL_ERROR", 0);
      const isFile = apiErr.code === "FILE_TOO_LARGE" || apiErr.code === "FILE_TYPE_NOT_ALLOWED";
      // 失敗時保留已選的身分別與檔案，方便重選
      setError({
        field: isFile ? "file" : undefined,
        message: messageForError(apiErr),
        hint: suggestionForError(apiErr.code),
      });
      if (apiErr.code === "APPLICATION_PENDING") void qc.invalidateQueries({ queryKey: MEMBER_ME_KEY });
    } finally {
      setUploading(false);
    }
  }

  return (
    <Card role="region" aria-label="身分別與申請">
      <CardTitle>身分別與申請</CardTitle>
      <dl className="m-0 grid grid-cols-[auto_1fr] gap-x-4 gap-y-2">
        <dt className="text-muted-foreground">目前身分別</dt>
        <dd className="m-0 text-right font-medium">{statusLabel("member_category", member.category)}</dd>
        {latest && (
          <>
            <dt className="text-muted-foreground">最近申請</dt>
            <dd className="m-0 text-right font-medium">
              {statusLabel("member_category", latest.category)}：
              <Badge data-testid="application-status" variant={STATUS_VARIANT[latest.status] ?? "neutral"}>
                {statusLabel("category_application", latest.status)}
              </Badge>
            </dd>
            <dt className="text-muted-foreground">申請時間</dt>
            <dd className="m-0 text-right font-medium">{latest.created_at.slice(0, 10)}</dd>
          </>
        )}
      </dl>
      {pending && <p role="status" className="m-0 text-sm">審核中，計價仍以目前身分別為準；審核完成前無法再送出新的申請。</p>}
      {latest?.status === "rejected" && (
        <p role="status" className="m-0 text-sm">
          申請未通過{latest.reject_reason ? `：${latest.reject_reason.replace(/[。.]+$/, "")}` : ""}。可重新申請。
        </p>
      )}

      {!pending && (
        <form className="flex flex-col" onSubmit={submit} noValidate>
          <div className="mb-4">
            <Label htmlFor="ca-category" className="mb-1 text-base font-bold">
              申請身分別
            </Label>
            <select
              className="h-11 w-full min-w-0 rounded-lg border border-input bg-white px-3 text-base shadow-xs outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 aria-invalid:border-2 aria-invalid:border-destructive"
              id="ca-category"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              aria-invalid={error?.field === "category" ? "true" : undefined}
              aria-describedby={error?.field === "category" ? "ca-error" : undefined}
            >
              <option value="">請選擇</option>
              {options.map((c) => (
                <option key={c} value={c}>
                  {statusLabel("member_category", c)}
                </option>
              ))}
            </select>
          </div>
          <div className="mb-4">
            <Label htmlFor="ca-file" className="mb-1 text-base font-bold">
              證明文件
            </Label>
            <Input
              className="h-auto member:h-auto py-2 file:mr-3 file:h-auto file:rounded-full file:bg-neutral-tint file:px-3 file:py-1"
              id="ca-file"
              ref={fileRef}
              type="file"
              accept=".jpg,.jpeg,.png,.pdf,image/jpeg,image/png,application/pdf"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              aria-invalid={error?.field === "file" ? "true" : undefined}
              aria-describedby={error?.field === "file" ? "ca-help ca-error" : "ca-help"}
            />
            <p id="ca-help" className="mb-0 mt-1 text-sm text-muted-foreground">
              JPG、PNG 或 PDF，5 MB 以內。
            </p>
          </div>
          {error && (
            <p id="ca-error" role="alert" className="mb-4 mt-0 text-destructive">
              <strong>{error.message}</strong>
              {error.hint && <span> {error.hint}</span>}
            </p>
          )}
          {uploading && (
            <p role="status" className="mb-4 mt-0">
              <progress aria-label="上傳進度" /> 上傳中…
            </p>
          )}
          <Button type="submit" className="w-full" disabled={uploading}>
            {uploading ? "上傳中…" : "送出申請"}
          </Button>
        </form>
      )}
    </Card>
  );
}
