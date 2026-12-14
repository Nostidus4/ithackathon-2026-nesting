import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// base './' so dist/ works from any folder served by a static server (offline-safe: no CDN at runtime).
export default defineConfig({
  base: "./",
  plugins: [react()],
  build: {
    chunkSizeWarningLimit: 700,
  },
});
