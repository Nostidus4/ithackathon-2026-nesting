import { useCallback, useLayoutEffect, useRef } from "react";

const reduced = () => typeof matchMedia !== "undefined" && matchMedia("(prefers-reduced-motion: reduce)").matches;
/** The element the user just pressed (the marker card or the button), read before the dialog takes focus. */
const originRect = (): DOMRect | null => {
  const a = document.activeElement as HTMLElement | null;
  return a && a !== document.body && a.getBoundingClientRect ? a.getBoundingClientRect() : null;
};

/** Shared-element growth: the dialog grows from the pressed element and shrinks back into it. Transform and opacity only; an interrupted animation is cancelled, never queued. */
export function useGrow<T extends HTMLElement>() {
  const ref = useRef<T | null>(null);
  const origin = useRef<DOMRect | null | undefined>(undefined);
  const anim = useRef<Animation | null>(null);
  if (origin.current === undefined) origin.current = originRect();
  const frames = (r: DOMRect): Keyframe[] => {
    const vw = innerWidth,
      vh = innerHeight;
    const sx = Math.max(0.05, r.width / vw),
      sy = Math.max(0.05, r.height / vh);
    return [
      { transform: `translate(${r.left}px, ${r.top}px) scale(${sx}, ${sy})`, opacity: 0.2 },
      { transform: "none", opacity: 1 },
    ];
  };
  const run = (rev: boolean, done?: () => void) => {
    const el = ref.current,
      r = origin.current;
    anim.current?.cancel();
    if (!el || !r || reduced()) {
      done?.();
      return;
    }
    el.style.transformOrigin = "0 0";
    const a = el.animate(frames(r), {
      duration: rev ? 220 : 300,
      easing: "cubic-bezier(.22,1,.36,1)",
      direction: rev ? "reverse" : "normal",
      fill: rev ? "forwards" : "none",
    });
    anim.current = a;
    a.onfinish = () => {
      done?.();
    };
    a.oncancel = () => {};
  };
  useLayoutEffect(() => {
    run(false);
    return () => anim.current?.cancel();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const close = useCallback((cb: () => void) => run(true, cb), []); // eslint-disable-line react-hooks/exhaustive-deps
  return { ref, close };
}
