import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const apiTarget = process.env.API_TARGET ?? "http://127.0.0.1:8000";
const chatTarget = process.env.CHAT_TARGET ?? "http://localhost:5678";
const chatPath = process.env.CHAT_PATH ?? "/webhook/us-accidents-chat/chat";

const proxy = {
  "/api": {
    target: apiTarget,
    changeOrigin: true,
    rewrite: (path: string) => path.replace(/^\/api/, ""),
  },
  "/chat": {
    target: chatTarget,
    changeOrigin: true,
    rewrite: () => chatPath,
  },
};

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy },
  preview: { port: 4173, proxy },
});
