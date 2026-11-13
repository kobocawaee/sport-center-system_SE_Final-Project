import QRCode from "qrcode";
import { useMemo } from "react";

/** 以 QR 矩陣（true＝深色模組）呈現內容；匯出供測試解碼。 */
export function qrMatrix(value: string): boolean[][] {
  const { modules } = QRCode.create(value, { errorCorrectionLevel: "M" });
  const n = modules.size;
  return Array.from({ length: n }, (_, y) => Array.from({ length: n }, (_, x) => !!modules.get(y, x)));
}

const QUIET = 4; // QR 規格建議的靜區（模組數）

/** 會員 QR：內容恰為 member_no。邊長 264px（含靜區），手機寬度（約 390px）可完整顯示。 */
export default function MemberQr({ value }: { value: string }) {
  const matrix = useMemo(() => qrMatrix(value), [value]);
  const size = matrix.length + QUIET * 2;
  return (
    <svg
      className="block aspect-square h-auto w-66 max-w-full"
      viewBox={`0 0 ${size} ${size}`}
      role="img"
      aria-label="會員 QR 碼"
      shapeRendering="crispEdges"
    >
      <rect width={size} height={size} fill="#ffffff" />
      {matrix.flatMap((row, y) =>
        row.map((on, x) =>
          on ? <rect key={`${x}-${y}`} x={x + QUIET} y={y + QUIET} width={1} height={1} fill="#0f172a" /> : null,
        ),
      )}
    </svg>
  );
}
