"""上傳檔案的儲存與驗證（證明文件）。儲存根目錄由 `Settings.storage_root` 提供。

資料庫只存相對於根目錄的路徑（例如 `certificates/<uuid>.pdf`）；不以靜態目錄對外提供，
下載一律經過有權限檢查的端點。
"""
import uuid
from pathlib import Path

from app.platform.errors import DomainError

MAX_FILE_BYTES = 5_242_880  # 5 MB
# 副檔名 → (儲存用副檔名, 檔案開頭特徵碼, Content-Type)
_TYPES: dict[str, tuple[str, bytes, str]] = {
    ".jpg": ("jpg", b"\xff\xd8\xff", "image/jpeg"),
    ".jpeg": ("jpg", b"\xff\xd8\xff", "image/jpeg"),
    ".png": ("png", b"\x89PNG\r\n\x1a\n", "image/png"),
    ".pdf": ("pdf", b"%PDF-", "application/pdf"),
}
MEDIA_TYPES = {ext: media for ext, _, media in _TYPES.values()}
HEAD_BYTES = 8


def detect_extension(filename: str | None, head: bytes) -> str:
    """副檔名與檔頭特徵碼都符合才回傳儲存用副檔名（jpg／png／pdf），否則 FILE_TYPE_NOT_ALLOWED。"""
    suffix = Path(filename or "").suffix.lower()
    spec = _TYPES.get(suffix)
    if spec is None or not head.startswith(spec[1]):
        raise DomainError("FILE_TYPE_NOT_ALLOWED")
    return spec[0]


def save_certificate(root: Path, ext: str, data: bytes) -> str:
    """寫入 `certificates/<uuid>.<ext>`，回傳相對路徑。"""
    rel = f"certificates/{uuid.uuid4()}.{ext}"
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return rel


def delete_file(root: Path, rel: str) -> None:
    """刪除已寫入的檔案（資料庫寫入失敗的補償）；檔案已不存在不算錯。"""
    resolve_path(root, rel).unlink(missing_ok=True)


def resolve_path(root: Path, rel: str) -> Path:
    """相對路徑轉絕對路徑，並確保落在儲存根目錄內（擋路徑穿越）。"""
    base = root.resolve()
    path = (base / rel).resolve()
    if not path.is_relative_to(base):
        raise DomainError("NOT_FOUND")
    return path
