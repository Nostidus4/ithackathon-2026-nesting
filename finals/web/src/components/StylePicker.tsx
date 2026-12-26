import { useEffect, useRef, useState } from "react";
import { Palette } from "lucide-react";
import "./showcase.css";

const styles = { studio: "Studio", blueprint: "Bản vẽ", atelier: "Xưởng may" };
export function StylePicker() {
  const [style, setStyle] = useState(() => {
    let saved = new URLSearchParams(location.search).get("style");
    try { saved ||= localStorage.getItem("cutplan.style"); } catch { /* Storage may be blocked. */ }
    return saved && Object.prototype.hasOwnProperty.call(styles, saved) ? saved : "studio";
  });
  useEffect(() => {
    document.documentElement.dataset.style = style;
  }, [style]);
  const menu = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    const close = (e: Event) => {
      if (menu.current && !menu.current.contains(e.target as Node)) menu.current.open = false;
    };
    document.addEventListener("pointerdown", close);
    document.addEventListener("focusin", close);
    return () => {
      document.removeEventListener("pointerdown", close);
      document.removeEventListener("focusin", close);
    };
  }, []);
  return <details className="style-menu" ref={menu} onKeyDown={e => {
    if (e.key === "Escape") e.currentTarget.open = false;
  }}>
    <summary title="Giao diện" aria-label="Giao diện"><Palette size={18}/></summary>
    <div className="styles" role="group" aria-label="Giao diện">
    {Object.entries(styles).map(([key, label]) =>
      <button key={key} title={label} aria-label={label} aria-pressed={style === key} onClick={() => {
        setStyle(key);
        if (menu.current) menu.current.open = false;
        try { localStorage.setItem("cutplan.style", key); } catch { /* The URL still preserves the selection. */ }
        const url = new URL(location.href);
        url.searchParams.set("style", key);
        history.replaceState(history.state, "", url);
      }}><i />{label}</button>)}
  </div></details>;
}
