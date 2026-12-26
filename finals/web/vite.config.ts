import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";

/** Preload the one text face used first (Inter, latin) and the landing photo, so neither waits for CSS or JS. */
function preloads(): Plugin {
  return {
    name: "nep-preloads",
    transformIndexHtml(_html, ctx) {
      const tags: { tag: string; attrs: Record<string, string | boolean>; injectTo: "head" }[] = [];
      const font = ctx.bundle && Object.keys(ctx.bundle).find((k) => /inter-latin-wght-normal.*\.woff2$/.test(k));
      if (font) tags.push({ tag: "link", injectTo: "head", attrs: { rel: "preload", as: "font", type: "font/woff2", href: "/" + font, crossorigin: "" } });
      const set = (e: string) => [720, 1200, 1800].map((w) => `/images/cutting-studio-${w}.${e} ${w}w`).join(", ");
      tags.push({ tag: "link", injectTo: "head", attrs: { rel: "preload", as: "image", type: "image/avif", imagesrcset: set("avif"), imagesizes: "(min-width: 900px) 1100px, 100vw", fetchpriority: "high" } });
      return tags;
    },
  };
}

export default defineConfig({
  base: "/",
  plugins: [react(), preloads()],
  server: { port: 5180, proxy: { "/api": "http://localhost:8700" } },
  build: { outDir: "dist", emptyOutDir: true, chunkSizeWarningLimit: 300, target: "es2020", cssCodeSplit: true,
    rollupOptions: { output: { manualChunks: { react: ["react", "react-dom"] } } } },
});
