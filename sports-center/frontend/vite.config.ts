import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// 前端同源：dev proxy 把 /api 轉給 api 容器，因此後端不需開 CORS
const target = process.env.API_PROXY_TARGET ?? "http://localhost:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { "/api": { target, changeOrigin: false } },
  },
});
