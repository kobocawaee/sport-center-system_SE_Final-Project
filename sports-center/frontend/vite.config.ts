import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import path from "node:path";
import { defineConfig } from "vitest/config";

// 前端同源：dev proxy 把 /api 轉給 api 容器，因此後端不需開 CORS
const target = process.env.API_PROXY_TARGET ?? "http://localhost:8000";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": path.resolve(import.meta.dirname, "./src") } },
  test: { setupFiles: ["./src/test/radixPolyfills.ts"] },
  server: {
    port: 5173,
    proxy: { "/api": { target, changeOrigin: false } },
  },
});
