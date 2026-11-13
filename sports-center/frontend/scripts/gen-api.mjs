// 由 OpenAPI 產生 src/api/schema.d.ts。以 node 讀環境變數，避免 npm script 的 shell 語法在 Windows 不通用。
import { spawnSync } from "node:child_process";

const target = process.env.API_PROXY_TARGET ?? "http://localhost:8000";
const r = spawnSync("npx", ["openapi-typescript", `${target}/openapi.json`, "-o", "src/api/schema.d.ts"], {
  stdio: "inherit",
  shell: true,
});
process.exit(r.status ?? 1);
