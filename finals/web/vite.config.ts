import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// No font/photo preloads on purpose: measured on Fast 4G + 4x CPU, they compete with the scripts, the
// stylesheet and /api/samples for bandwidth and delay the order list by about 400 ms. The font swaps in
// (size-matched fallback) and the photo loads right after the first paint.
export default defineConfig({
  base: "/",
  plugins: [react()],
  server: { port: 5180, proxy: { "/api": "http://localhost:8700" } },
  build: {
    outDir: "dist",
    emptyOutDir: true,
    chunkSizeWarningLimit: 300,
    target: "es2020",
    cssCodeSplit: true,
    rollupOptions: { output: { manualChunks: { react: ["react", "react-dom"] } } },
  },
});
