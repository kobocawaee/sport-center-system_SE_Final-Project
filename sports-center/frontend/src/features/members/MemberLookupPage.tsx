import { useEffect, useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError, messageForError, parseApiError } from "../../shared/errors";
import { useAuth } from "../auth/AuthProvider";
import { Can } from "../auth/RequireAuth";
import ConfirmResetDialog from "./ConfirmResetDialog";
import InitialPasswordDialog from "./InitialPasswordDialog";
import MemberCard from "./MemberCard";
import MemberFormDialog from "./MemberFormDialog";
import { SEARCH_LIMIT, searchMembers, type MemberOut } from "./memberApi";

type Dialog = { type: "create" } | { type: "edit"; member: MemberOut } | { type: "reset"; member: MemberOut } | null;
type Shown = { value: string; context: string; memberId: number };

/** 工作人員的會員查詢頁 `/s/members`：查詢列、結果卡片、代註冊、編輯、重設密碼。 */
export default function MemberLookupPage() {
  const { logout } = useAuth();
  const [q, setQ] = useState("");
  const [qError, setQError] = useState<string | null>(null);
  const [results, setResults] = useState<MemberOut[] | null>(null); // null＝尚未查詢
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [dialog, setDialog] = useState<Dialog>(null);
  const [shown, setShown] = useState<Shown | null>(null); // 初始密碼（只存在記憶體，完成後清除）
  const [notice, setNotice] = useState<string | null>(null);
  const h1Ref = useRef<HTMLHeadingElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const registerRef = useRef<HTMLButtonElement>(null);
  const titles = useRef(new Map<number, HTMLHeadingElement | null>());
  const afterClose = useRef<() => void>(() => undefined);
  const seq = useRef(0); // 防止較早送出的查詢晚到而覆蓋結果

  useEffect(() => {
    document.title = "會員查詢｜運動中心";
    h1Ref.current?.focus(); // 換頁後焦點移到 h1（EXPERIENCE.md）
  }, []);

  const focusCard = (id: number) => () => setTimeout(() => (titles.current.get(id) ?? h1Ref.current)?.focus(), 0);
  const focusAfterClose = (e: Event) => {
    e.preventDefault(); // 焦點由本頁決定（觸發元素可能已改變）
    afterClose.current();
  };

  // 工作階段失效：登出後由 RequireAuth 導回登入頁（對話內的 UNAUTHENTICATED 也走這裡）
  const onUnauthenticated = () => void logout().catch(() => undefined);

  function failed(err: unknown): string {
    const e = err instanceof ApiError ? err : parseApiError(0, null);
    if (e.code === "UNAUTHENTICATED") onUnauthenticated();
    return messageForError(e);
  }

  async function search(e: FormEvent) {
    e.preventDefault();
    const term = q.trim();
    setNotice(null);
    setSearchError(null);
    if (!term) {
      setQError("請輸入會員編號、姓名或電話");
      inputRef.current?.focus();
      return;
    }
    setQError(null);
    const mine = ++seq.current;
    setSearching(true);
    try {
      const rows = await searchMembers(term);
      if (mine === seq.current) setResults(rows);
    } catch (err) {
      if (mine === seq.current) {
        setResults(null);
        setSearchError(failed(err));
      }
    } finally {
      if (mine === seq.current) setSearching(false);
    }
  }

  function replaceMember(m: MemberOut) {
    setResults((rows) => rows && rows.map((r) => (r.id === m.id ? m : r)));
  }

  return (
    <div>
      <h1 ref={h1Ref} tabIndex={-1} className="m-0 mb-4 text-xl font-bold outline-none">會員查詢</h1>

      <div className="mb-4 flex flex-wrap items-end gap-3">
        <form role="search" aria-label="會員查詢" onSubmit={search} noValidate className="flex flex-wrap items-start gap-3">
          <div className="grid gap-1">
            <Label htmlFor="member-q">查詢會員</Label>
            <Input
              id="member-q"
              ref={inputRef}
              value={q}
              autoComplete="off"
              className="w-72 max-w-full"
              onChange={(e) => setQ(e.target.value)}
              aria-invalid={qError ? "true" : undefined}
              aria-describedby={qError ? "member-q-error" : "member-q-help"}
            />
            {qError ? (
              <p id="member-q-error" className="m-0 font-bold text-destructive">{qError}</p>
            ) : (
              <p id="member-q-help" className="m-0 text-[13px] text-muted-foreground">以會員編號、姓名或電話查詢</p>
            )}
          </div>
          <Button type="submit" className="mt-[22px]" disabled={searching}>{searching ? "查詢中…" : "查詢"}</Button>
        </form>
        <Can permission="register_member">
          <Button
            ref={registerRef}
            type="button"
            variant="outline"
            className="mb-[22px] ml-auto"
            onClick={() => {
              setNotice(null);
              afterClose.current = () => registerRef.current?.focus();
              setDialog({ type: "create" });
            }}
          >
            代註冊
          </Button>
        </Can>
      </div>

      <p role="status" className="m-0 mb-3 min-h-5 text-success-on-tint">{notice}</p>
      {searchError && <p role="alert" className="mb-3 mt-0 font-bold text-destructive">{searchError}</p>}

      <h2 className="sr-only">查詢結果</h2>
      {results && results.length === 0 && (
        <div className="rounded-md border border-border bg-white p-4">
          <p className="m-0 font-bold">查無資料</p>
          <p className="m-0 text-[13px] text-muted-foreground">請確認會員編號、姓名或電話是否正確；若對方還不是會員，可按「代註冊」。</p>
        </div>
      )}
      {results && results.length >= SEARCH_LIMIT && (
        <p className="mt-0 mb-3 text-[13px] text-muted-foreground">最多顯示 {SEARCH_LIMIT} 筆，請輸入更完整的會員編號、姓名或電話縮小範圍。</p>
      )}
      <div className="grid gap-4">
        {results?.map((m) => (
          <MemberCard
            key={m.id}
            member={m}
            ref={(el) => {
              titles.current.set(m.id, el);
            }}
            onEdit={(member) => {
              setNotice(null);
              afterClose.current = focusCard(member.id);
              setDialog({ type: "edit", member });
            }}
            onReset={(member) => {
              setNotice(null);
              afterClose.current = focusCard(member.id);
              setDialog({ type: "reset", member });
            }}
          />
        ))}
      </div>

      {dialog?.type === "create" && (
        <MemberFormDialog
          mode="create"
          onUnauthenticated={onUnauthenticated}
          onCancel={() => setDialog(null)}
          onCloseAutoFocus={focusAfterClose}
          onDone={({ initial_password, ...member }) => {
            // 先關閉代註冊對話，再開初始密碼對話（Dialog 上不疊 Dialog）
            setDialog(null);
            setQ(member.member_no);
            setQError(null);
            setSearchError(null);
            setResults([member]);
            afterClose.current = () => undefined; // 關閉表單時不搶焦點：此刻焦點要留在初始密碼對話的「複製」，「完成」後才回卡片標題
            setShown({ value: initial_password, context: `已為 ${member.name}（${member.member_no}）完成註冊`, memberId: member.id });
          }}
        />
      )}
      {dialog?.type === "edit" && (
        <MemberFormDialog
          key={dialog.member.id}
          mode="edit"
          member={dialog.member}
          onUnauthenticated={onUnauthenticated}
          onCancel={() => setDialog(null)}
          onCloseAutoFocus={focusAfterClose}
          onDone={(saved) => {
            replaceMember(saved);
            setDialog(null);
            setNotice(`已更新：${saved.name}`);
          }}
        />
      )}
      <ConfirmResetDialog
        member={dialog?.type === "reset" ? dialog.member : null}
        onClose={() => setDialog(null)}
        onUnauthenticated={onUnauthenticated}
        onCloseAutoFocus={focusAfterClose}
        onReset={(member, initialPassword) => {
          setDialog(null);
          afterClose.current = () => undefined; // 同上：確認對話關閉時不搶焦點
          setShown({ value: initialPassword, context: `已重設 ${member.name}（${member.member_no}）的密碼，舊密碼與目前的登入已失效`, memberId: member.id });
        }}
      />
      <InitialPasswordDialog
        password={shown?.value ?? null}
        context={shown?.context ?? ""}
        onCloseAutoFocus={focusAfterClose}
        onDone={() => {
          if (shown) afterClose.current = focusCard(shown.memberId);
          setShown(null); // 密碼自記憶體清除
        }}
      />
    </div>
  );
}
