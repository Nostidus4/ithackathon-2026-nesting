import { useEffect, useState } from "react";
import { useSummary } from "./data";
import { useRoute, go } from "./route";
import Overview from "./pages/Overview";
import Compare from "./pages/Compare";
import Viewer from "./pages/Viewer";
import Analysis from "./pages/Analysis";
import Upload from "./pages/Upload";
import { Note } from "./components/ui";

const PAGES = [
  { k: "overview", l: "Tổng quan" },
  { k: "compare", l: "So sánh thuật toán" },
  { k: "viewer", l: "Trình xem bố cục" },
  { k: "analysis", l: "Phân tích" },
  { k: "upload", l: "Upload" },
];

function useTheme() {
  const [t, setT] = useState<"light" | "dark">(() => {
    const u = new URLSearchParams(window.location.hash.split("?")[1] || "").get("theme");
    if (u === "light" || u === "dark") return u;
    try { const s = localStorage.getItem("kas-theme"); if (s === "light" || s === "dark") return s; } catch { /* ignore */ }
    return window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  });
  useEffect(() => {
    document.documentElement.dataset.theme = t;
    try { localStorage.setItem("kas-theme", t); } catch { /* ignore */ }
  }, [t]);
  return [t, setT] as const;
}

export default function App() {
  const { summary, error } = useSummary();
  const route = useRoute();
  const [theme, setTheme] = useTheme();
  return (
    <div className="app">
      <header className="top">
        <div className="brand"><span className="logo" aria-hidden>▲</span><div><b>KAS</b><small>Kit-Aware Sparrow · demo</small></div></div>
        <nav aria-label="Trang">
          {PAGES.map((p) => (
            <a key={p.k} href={`#/${p.k}`} className={route.page === p.k ? "on" : ""} aria-current={route.page === p.k ? "page" : undefined}>{p.l}</a>
          ))}
        </nav>
        <button className="btn" onClick={() => setTheme(theme === "dark" ? "light" : "dark")} aria-label="Đổi giao diện sáng/tối">{theme === "dark" ? "☀ Sáng" : "☾ Tối"}</button>
      </header>
      <main>
        {error && <div className="note warn">Không tải được dữ liệu ({error}). Hãy chạy <code>build_data_v2.py</code> và phục vụ qua HTTP (không mở bằng file://).</div>}
        {!summary && !error && <div className="loading">Đang tải dữ liệu…</div>}
        {summary && route.page === "overview" && <Overview s={summary} />}
        {summary && route.page === "compare" && <Compare s={summary} q={route.q} />}
        {summary && route.page === "viewer" && <Viewer s={summary} q={route.q} />}
        {summary && route.page === "analysis" && <Analysis s={summary} />}
        {summary && route.page === "upload" && <Upload />}
        {summary && !PAGES.some((p) => p.k === route.page) && <Note kind="warn">Trang không tồn tại. <a href="#/overview" onClick={() => go("overview")}>Về tổng quan</a></Note>}
      </main>
      <footer>
        Dữ liệu sinh lúc {summary?.generated ?? "…"} từ <code>results/bench/**</code> bằng <code>experiments/dashboard/build_data_v2.py</code>. Kiểm tra chính thức: checker của ban tổ chức.
      </footer>
    </div>
  );
}
