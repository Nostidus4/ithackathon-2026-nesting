/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: ["selector", '[data-theme="dark"]'],
  theme: {
    extend: {
      colors: {
        bg: "var(--bg)", surface: "var(--surface)", surface2: "var(--surface-2)", line: "var(--line)",
        fg: "var(--text)", muted: "var(--muted)", kas: "var(--kas)", "kas-soft": "var(--kas-soft)",
        rival: "var(--rival)", base: "var(--base)", good: "var(--good)", bad: "var(--bad)", warn: "var(--warn)",
      },
      fontFamily: {
        sans: ['"Inter Variable"', "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono Variable"', "ui-monospace", "monospace"],
      },
      fontSize: { "hero": ["clamp(3rem,8vw,4.5rem)", { lineHeight: "1.05", letterSpacing: "-0.03em" }] },
      borderRadius: { xl: "14px", "2xl": "18px" },
    },
  },
  plugins: [],
};
