/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "var(--bg)", surface: "var(--surface)", surface2: "var(--surface-2)", line: "var(--line)", "line-strong": "var(--line-strong)",
        fg: "var(--text)", muted: "var(--muted)", accent: "var(--accent)", "accent-soft": "var(--accent-soft)", ink: "var(--ink)",
        good: "var(--good)", "good-soft": "var(--good-soft)", bad: "var(--bad)", "bad-soft": "var(--bad-soft)", warn: "var(--warn)", "warn-soft": "var(--warn-soft)",
      },
      fontFamily: {
        sans: ['"Inter Variable"', '"Inter Fallback"', "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono Variable"', "ui-monospace", "monospace"],
      },
      borderRadius: { DEFAULT: "6px", md: "8px", lg: "10px" },
    },
  },
  plugins: [],
};
