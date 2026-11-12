// 身分別申請：檔案預檢與可申請的身分別。規則與後端一致（伺服器端才是安全邊界）。
export const MAX_FILE_BYTES = 5_242_880; // 5 MB
export const ALLOWED_EXTENSIONS = [".jpg", ".jpeg", ".png", ".pdf"] as const;
export const APPLICABLE_CATEGORIES = ["senior", "disabled", "local_resident"] as const;

/** 目前身分別以外的可申請身分別（變更申請，R11）。 */
export function applicableCategories(current: string): string[] {
  return APPLICABLE_CATEGORIES.filter((c) => c !== current);
}

/** 回傳錯誤訊息；通過回 null。只檢查大小與副檔名，內容由伺服器驗證。 */
export function validateCertificateFile(file: File | null | undefined): string | null {
  if (!file) return "請選擇證明文件";
  const name = file.name.toLowerCase();
  if (!ALLOWED_EXTENSIONS.some((ext) => name.endsWith(ext))) return "請改上傳 JPG、PNG 或 PDF，5 MB 以內。";
  if (file.size > MAX_FILE_BYTES) return "請換一個較小的檔案（JPG、PNG 或 PDF，5 MB 以內）。";
  return null;
}
