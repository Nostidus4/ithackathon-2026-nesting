import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// base './' so dist/ works from any folder served by `python -m http.server`.
export default defineConfig({
  base: "./",
  plugins: [react()],
  build: { chunkSizeWarningLimit: 900 },
});
