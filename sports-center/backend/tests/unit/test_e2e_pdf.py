"""Story 10.1 示範 PDF：提交的檔案本身要通過結構檢查，且檢查函式要真的擋得住損壞檔。"""
import re

import pytest

from tests.e2e.pdf import SAMPLE_PDF, is_structurally_valid_pdf, make_valid_pdf

pytestmark = pytest.mark.unit


def test_提交的示範PDF結構完整():
    assert SAMPLE_PDF.is_file()
    data = SAMPLE_PDF.read_bytes()
    assert b"\r" not in data  # 被換行轉換（autocrlf）改成 CRLF 會讓 xref 偏移全部錯位
    assert is_structurally_valid_pdf(data)


def test_產生器的輸出通過檢查():
    assert is_structurally_valid_pdf(make_valid_pdf("hello"))


def _entry_offset(data: bytes, obj_num: int) -> re.Match:
    """找出 xref 表中第 obj_num 個項目的偏移欄（10 位數字）。"""
    xref_at = int(re.search(rb"startxref\s+(\d+)", data).group(1))
    table = data[xref_at:]
    entries = list(re.finditer(rb"(\d{10}) (\d{5}) ([nf]) ?\n", table))
    m = entries[obj_num]
    return re.compile(re.escape(m.group(0))).search(data, xref_at)


def _corrupt_object_offset(data: bytes) -> bytes:
    m = _entry_offset(data, 3)  # 物件 3 的偏移加 1，仍是 10 位數字
    old = m.group(0)
    new = f"{int(old[:10]) + 1:010d}".encode() + old[10:]
    return data[: m.start()] + new + data[m.end():]


def _corrupt_startxref(data: bytes) -> bytes:
    return re.sub(rb"startxref\n\d+\n", b"startxref\n9\n", data)


def _drop_xref_entries(data: bytes) -> bytes:
    """表頭宣稱 6 項，實際只留 2 項。"""
    m = re.search(rb"(xref\n0 6\n)((?:\d{10} \d{5} [nf] \n){6})", data)
    kept = b"".join(m.group(2).splitlines(keepends=True)[:2])
    return data[: m.start(2)] + kept + data[m.end(2):]


@pytest.mark.parametrize(
    "mutate",
    [
        pytest.param(lambda d: d[len(b"%PDF-"):], id="缺檔頭"),
        pytest.param(lambda d: d.replace(b"%PDF-", b"%PXF-", 1), id="檔頭錯字"),
        pytest.param(lambda d: d[:-30], id="截斷"),
        pytest.param(lambda d: d.replace(b"%%EOF", b""), id="缺EOF"),
        pytest.param(lambda d: d.replace(b"\n", b"\r\n"), id="換行被轉成CRLF"),
        pytest.param(_corrupt_startxref, id="startxref指錯位置"),
        pytest.param(_corrupt_object_offset, id="xref項目偏移錯"),
        pytest.param(_drop_xref_entries, id="xref項目數不足"),
        pytest.param(lambda d: b"", id="空檔"),
        pytest.param(lambda d: b"Demo senior certificate\n", id="純文字"),
    ],
)
def test_損壞的PDF會被擋下(mutate):
    good = make_valid_pdf("hello")
    assert is_structurally_valid_pdf(good)
    bad = mutate(good)
    assert bad != good
    assert not is_structurally_valid_pdf(bad)
