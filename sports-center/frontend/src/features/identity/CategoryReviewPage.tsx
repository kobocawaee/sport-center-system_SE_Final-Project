import { useCallback, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ApiError, messageForError, parseApiError } from "../../shared/errors";
import { statusLabel } from "../../shared/statusLabels";
import { useAuth } from "../auth/AuthProvider";
import { certificateUrl, listPendingApplications, type PendingApplication } from "./categoryReviewApi";
import ReviewDialog, { type ReviewTarget } from "./ReviewDialog";

const formatTime = (iso: string) => iso.slice(0, 16).replace("T", " ");

/** 證明文件預覽（EXPERIENCE.md）：圖片內嵌；PDF 以新分頁開啟。皆走需登入的下載端點。 */
function CertificatePreview({ application }: { application: PendingApplication }) {
  const [open, setOpen] = useState(false);
  const [broken, setBroken] = useState(false);
  const toggle = () => {
    if (!open) setBroken(false); // 重新展開時重試載入
    setOpen(!open);
  };
  const label = `${application.member_name}（${application.member_no}）`;
  if (application.document_type === "pdf") {
    return (
      <a
        href={certificateUrl(application.id)}
        target="_blank"
        rel="noopener noreferrer"
        aria-label={`開啟證明文件（PDF，新分頁）：${label}`}
        className="text-primary underline underline-offset-2"
      >
        開啟 PDF
      </a>
    );
  }
  const panelId = `certificate-${application.id}`;
  return (
    <div>
      <Button
        variant="outline"
        size="sm"
        aria-expanded={open}
        aria-controls={panelId}
        aria-label={`${open ? "收合" : "預覽"}證明文件：${label}`}
        onClick={toggle}
      >
        {open ? "收合預覽" : "預覽證明文件"}
      </Button>
      <div id={panelId} hidden={!open} className="mt-2">
        {open &&
          (broken ? (
            <p role="alert" className="m-0 text-destructive">
              無法載入證明文件
            </p>
          ) : (
            <img
              src={certificateUrl(application.id)}
              alt={`${label}的證明文件`}
              onError={() => setBroken(true)}
              className="max-h-80 max-w-full rounded-md border border-border"
            />
          ))}
      </div>
    </div>
  );
}

/** 工作人員的「身分別審核」頁 `/s/category-review`：待審清單、證明文件預覽、通過／駁回。 */
export default function CategoryReviewPage() {
  const { logout } = useAuth();
  const [rows, setRows] = useState<PendingApplication[] | null>(null); // null＝載入中
  const [loadError, setLoadError] = useState<string | null>(null);
  const [target, setTarget] = useState<ReviewTarget>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const h1Ref = useRef<HTMLHeadingElement>(null);
  const opener = useRef<HTMLElement | null>(null);

  // logout 每次重繪都是新函式；用 ref 保存，避免 load 隨之改變而重跑 effect（重抓清單、搶走焦點）
  const logoutRef = useRef(logout);
  logoutRef.current = logout;

  const load = useCallback(async () => {
    try {
      setRows(await listPendingApplications());
      setLoadError(null);
    } catch (err) {
      const e = err instanceof ApiError ? err : parseApiError(0, null);
      if (e.code === "UNAUTHENTICATED") void logoutRef.current().catch(() => undefined);
      setLoadError(messageForError(e));
    }
  }, []);

  useEffect(() => {
    document.title = "身分別審核｜運動中心";
    h1Ref.current?.focus(); // 換頁後焦點移到 h1（EXPERIENCE.md）
    void load();
  }, [load]);

  function openDialog(application: PendingApplication, decision: "approve" | "reject", button: HTMLElement) {
    opener.current = button;
    setNotice(null);
    setTarget({ application, decision });
  }

  // 關閉後焦點：觸發的那一列可能已移除，退回 h1
  const afterClose = (e: Event) => {
    e.preventDefault();
    const el = opener.current;
    setTimeout(() => (el && el.isConnected ? el : h1Ref.current)?.focus(), 0);
  };

  return (
    <div className="flex flex-col gap-4">
      <h1 ref={h1Ref} tabIndex={-1} className="m-0 text-2xl font-bold outline-none">
        身分別審核
      </h1>
      <div role="status" className="text-sm">
        {notice}
      </div>
      {loadError && (
        <p role="alert" className="m-0 flex items-center gap-3 text-destructive">
          <strong>{loadError}</strong>
          <Button variant="outline" size="sm" onClick={() => void load()}>
            重新載入
          </Button>
        </p>
      )}
      {rows === null && !loadError && <p className="m-0">載入中…</p>}
      {rows !== null && rows.length === 0 && <p className="m-0 text-muted-foreground">目前沒有待審核的申請</p>}
      {rows !== null && rows.length > 0 && (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>會員編號</TableHead>
              <TableHead>姓名</TableHead>
              <TableHead>目前身分別</TableHead>
              <TableHead>申請身分別</TableHead>
              <TableHead>申請時間</TableHead>
              <TableHead>證明文件</TableHead>
              <TableHead>審核</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((r) => {
              const who = `${r.member_name}（${r.member_no}）申請${statusLabel("member_category", r.category)}`;
              return (
                <TableRow key={r.id}>
                  <TableCell>{r.member_no}</TableCell>
                  <TableCell className="whitespace-normal">{r.member_name}</TableCell>
                  <TableCell>{statusLabel("member_category", r.member_category)}</TableCell>
                  <TableCell>{statusLabel("member_category", r.category)}</TableCell>
                  <TableCell>{formatTime(r.created_at)}</TableCell>
                  <TableCell className="align-top">
                    <CertificatePreview application={r} />
                  </TableCell>
                  <TableCell className="align-top">
                    <div className="flex gap-2">
                      <Button size="sm" aria-label={`通過：${who}`} onClick={(e) => openDialog(r, "approve", e.currentTarget)}>
                        通過
                      </Button>
                      <Button
                        size="sm"
                        variant="destructive"
                        aria-label={`駁回：${who}`}
                        onClick={(e) => openDialog(r, "reject", e.currentTarget)}
                      >
                        駁回
                      </Button>
                    </div>
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      )}
      <ReviewDialog
        target={target}
        onClose={() => setTarget(null)}
        onCloseAutoFocus={afterClose}
        onFailed={() => void load()}
        onDone={(application, saved) => {
          setTarget(null);
          setRows((old) => (old ? old.filter((r) => r.id !== application.id) : old));
          setNotice(
            saved.status === "approved"
              ? `已通過 ${application.member_name} 的申請，身分別為「${statusLabel("member_category", saved.category)}」`
              : `已駁回 ${application.member_name} 的申請`,
          );
        }}
      />
    </div>
  );
}
