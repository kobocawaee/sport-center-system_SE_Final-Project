import { describe, expect, it } from "vitest";
import { MAX_FILE_BYTES, applicableCategories, validateCertificateFile } from "./applicationForm";

const file = (name: string, size = 10) => new File([new Uint8Array(size)], name);

describe("validateCertificateFile", () => {
  it("未選檔", () => expect(validateCertificateFile(null)).toBe("請選擇證明文件"));
  it.each(["a.pdf", "a.PNG", "a.jpg", "a.jpeg"])("接受 %s", (n) => expect(validateCertificateFile(file(n))).toBeNull());
  it.each(["a.exe", "a.gif", "pdf"])("拒絕格式 %s", (n) => expect(validateCertificateFile(file(n))).toMatch(/JPG、PNG 或 PDF/));
  it("剛好 5 MB 接受、多 1 位元組拒絕", () => {
    expect(validateCertificateFile(file("a.pdf", MAX_FILE_BYTES))).toBeNull();
    expect(validateCertificateFile(file("a.pdf", MAX_FILE_BYTES + 1))).toMatch(/較小的檔案/);
  });
});

describe("applicableCategories", () => {
  it("排除目前身分別，不含 general", () => {
    expect(applicableCategories("general")).toEqual(["senior", "disabled", "local_resident"]);
    expect(applicableCategories("senior")).toEqual(["disabled", "local_resident"]);
  });
});
