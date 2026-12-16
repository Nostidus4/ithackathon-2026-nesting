/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: ["selector", '[data-theme="dark"]'],
  theme: {
    extend: {
      colors: {
        bg: "var(--bg)", surface: "var(--surface)", surface2: "var(--surface-2)", surface3: "var(--surface-3)", line: "var(--line)", "line-strong": "var(--line-strong)", subtle: "var(--subtle)",
        "good-soft": "var(--good-soft)", "bad-soft": "var(--bad-soft)", "rival-soft": "var(--rival-soft)", "rival-fill": "var(--rival-fill)",
        fg: "var(--text)", muted: "var(--muted)", kas: "var(--kas)", "kas-soft": "var(--kas-soft)",
        rival: "var(--rival)", base: "var(--base)", good: "var(--good)", bad: "var(--bad)", warn: "var(--warn)",
      },
      fontFamily: {
        sans: ['"Inter Variable"', "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono Variable"', "ui-monospace", "monospace"],
      },
      fontSize: { "hero": ["clamp(3rem,8vw,4.5rem)", { lineHeight: "1.05", letterSpacing: "-0.03em" }] },
      borderRadius: { lg: "8px", xl: "12px", "2xl": "16px" },
    },
  },
  plugins: [],
};
