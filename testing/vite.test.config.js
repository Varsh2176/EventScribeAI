import path from "path";
import { fileURLToPath } from "url";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const frontendRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../frontend");

export default defineConfig({
  root: frontendRoot,
  plugins: [react()],
  server: {
    port: 5174,
    strictPort: true,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8010",
        changeOrigin: true,
      },
    },
  },
});
