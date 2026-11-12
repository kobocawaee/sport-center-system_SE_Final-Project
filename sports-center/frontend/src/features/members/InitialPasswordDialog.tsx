import { useEffect, useRef, useState } from "react";
import { AlertDialog, AlertDialogContent, AlertDialogDescription, AlertDialogHeader, AlertDialogTitle } from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";

type Props = {
  /** 初始密碼；null＝未開啟。只存在於呼叫端的 state，`onDone` 後由呼叫端清除。 */
  password: string | null;
  /** 對話說明用：「已為 王小明（M000001）完成註冊」之類的一句話 */
  context: string;
  onDone: () => void;
  onCloseAutoFocus: (e: Event) => void;
};

/**
 * 初始密碼顯示（EXPERIENCE.md「初始密碼顯示」）：只顯示一次。
 * 焦點預設在「複製」；須勾選「我已將密碼交給會員」才能按「完成」（以 aria-disabled 停用）；Esc 與點外部都不關閉。
 */
export default function InitialPasswordDialog({ password, context, onDone, onCloseAutoFocus }: Props) {
  const [confirmed, setConfirmed] = useState(false);
  const [copyMsg, setCopyMsg] = useState("");
  const copyRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    setConfirmed(false);
    setCopyMsg("");
  }, [password]);

  async function copy() {
    if (!password) return;
    try {
      await navigator.clipboard.writeText(password);
      setCopyMsg("已複製");
    } catch {
      setCopyMsg("複製失敗，請手動選取密碼");
    }
  }

  return (
    <AlertDialog open={password !== null}>
      <AlertDialogContent
        onEscapeKeyDown={(e) => e.preventDefault()}
        onOpenAutoFocus={(e) => {
          e.preventDefault();
          copyRef.current?.focus();
        }}
        onCloseAutoFocus={onCloseAutoFocus}
      >
        <AlertDialogHeader>
          <AlertDialogTitle>初始密碼（只顯示一次）</AlertDialogTitle>
          <AlertDialogDescription>
            {context}。初始密碼：
            <strong id="initial-password-value" className="ml-1 select-all font-mono text-base text-foreground">
              {password}
            </strong>
          </AlertDialogDescription>
        </AlertDialogHeader>
        <p className="m-0 font-bold text-destructive">請交給會員，關閉後無法再查看。</p>
        <div className="flex items-center gap-3">
          <Button ref={copyRef} type="button" variant="outline" onClick={() => void copy()} aria-describedby="initial-password-value">
            複製
          </Button>
          <span role="status" className="text-sm text-success-on-tint">{copyMsg}</span>
        </div>
        <div className="flex items-center gap-2">
          <Checkbox id="initial-password-confirm" checked={confirmed} onCheckedChange={(c) => setConfirmed(c === true)} />
          <Label htmlFor="initial-password-confirm">我已將密碼交給會員</Label>
        </div>
        <div className="flex flex-col items-end gap-1">
          <Button
            type="button"
            aria-disabled={!confirmed}
            aria-describedby={confirmed ? undefined : "initial-password-hint"}
            className={confirmed ? undefined : "cursor-not-allowed bg-neutral-tint text-neutral-on-tint hover:bg-neutral-tint"}
            onClick={() => confirmed && onDone()}
          >
            完成
          </Button>
          <span id="initial-password-hint" className="text-[13px] text-muted-foreground">{confirmed ? "" : "請先勾選確認"}</span>
        </div>
      </AlertDialogContent>
    </AlertDialog>
  );
}
