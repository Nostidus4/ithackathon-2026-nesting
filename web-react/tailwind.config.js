/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: ["selector", '[data-theme="dark"]'],
  theme: {
    extend: {
      colors: {
        bg: "var(--bg)", surface: "var(--surface)", surface2: "var(--surface-2)", surface3: "var(--surface-3)", line: "var(--line)", "line-strong": "var(--line-strong)", subtle: "var(--subtle)",
        "good-soft": "var(--good-soft)", "bad-soft": "var(--bad-soft)", "rival-soft": "var(--rival-soft)", "rival-fill": "var(--rival-fill)",
        fg: "var(--text)", muted: "var(--muted)", kas: "var(--kas-text)", sig: "var(--kas)", ink: "var(--ink)", paper: "var(--bg)", "kas-soft": "var(--kas-soft)",
        rival: "var(--rival)", base: "var(--base)", good: "var(--good)", bad: "var(--bad)", warn: "var(--warn)",
      },
      fontFamily: {
        sans: ['"Archivo Variable"', "ui-sans-serif", "system-ui", "sans-serif"],
        serif: ['"Newsreader Variable"', "Georgia", "serif"],
        display: ['"Archivo Variable"', '"Arial Narrow"', "sans-serif"],
        mono: ['"JetBrains Mono Variable"', "ui-monospace", "monospace"],
      },
      fontSize: { "hero": ["clamp(3rem,8vw,4.5rem)", { lineHeight: "1.05", letterSpacing: "-0.03em" }] },
      borderRadius: { none: "0", sm: "0", DEFAULT: "1px", md: "1px", lg: "2px", xl: "2px", "2xl": "2px" },
    },
  },
  plugins: [],
};
