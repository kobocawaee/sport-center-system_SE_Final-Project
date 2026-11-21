"""最小 PDF 的產生器與結構檢查（含正確的 xref 偏移），供證明文件相關測試使用。"""
import re
from pathlib import Path

# 提交進 repo 的示範證明文件（docs/demo/flow-a.md 步驟 4 也上傳這份）；e2e 直接讀它，不現做
SAMPLE_PDF = Path(__file__).resolve().parent / "fixtures" / "sample-certificate.pdf"


def make_valid_pdf(text: str = "Demo certificate") -> bytes:
    """一頁、一行文字的 PDF 1.4；xref 與 startxref 的偏移皆為實際位置。"""
    stream = f"BT /F1 18 Tf 72 720 Td ({text}) Tj ET".encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref_at = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode() + b"0000000000 65535 f \n"
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_at}\n%%EOF\n".encode()
    return bytes(out)


def is_structurally_valid_pdf(data: bytes) -> bool:
    """檢查檔頭、EOF、startxref 指向 xref、每個 xref 項目指向對應的 `N 0 obj`。"""
    if not data.startswith(b"%PDF-") or not data.rstrip().endswith(b"%%EOF"):
        return False
    m = re.search(rb"startxref\s+(\d+)\s+%%EOF\s*$", data)
    if not m or not data[int(m.group(1)):].startswith(b"xref"):
        return False
    table = data[int(m.group(1)):]
    head = re.match(rb"xref\s+0 (\d+)\s+", table)
    if not head:
        return False
    entries = re.findall(rb"(\d{10}) (\d{5}) ([nf]) ?\r?\n", table[head.end():])
    if len(entries) < int(head.group(1)):
        return False
    for num, (off, _gen, kind) in enumerate(entries[: int(head.group(1))]):
        if kind == b"n" and not data[int(off):].startswith(f"{num} 0 obj".encode()):
            return False
    return True
