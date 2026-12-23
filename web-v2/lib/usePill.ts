import { type CSSProperties, type RefObject, useEffect, useLayoutEffect, useRef, useState } from "react";

const useIsomorphicLayoutEffect = typeof window === "undefined" ? useEffect : useLayoutEffect;

/**
 * Highlight that slides to the active item of a bar (the item marked with ``data-pill``).
 * Measured inside the bar, so scrolling or a page change cannot move it.
 */
export function usePill<T extends HTMLElement>(active: string): { bar: RefObject<T>; pill: CSSProperties } {
  const bar = useRef<T>(null);
  const shown = useRef(false);
  const [pill, setPill] = useState<CSSProperties>({ opacity: 0 });
  useIsomorphicLayoutEffect(() => {
    const root = bar.current;
    if (!root) return;
    const measure = (slide: boolean) => {
      const item = root.querySelector<HTMLElement>("[data-pill]");
      if (!item || !item.offsetWidth) {
        shown.current = false;
        setPill({ opacity: 0 });
        return;
      }
      setPill({
        width: item.offsetWidth,
        height: item.offsetHeight,
        transform: `translate(${item.offsetLeft}px, ${item.offsetTop}px)`,
        // No slide on the first view or when the window changes: the highlight is simply there.
        transition: slide && shown.current ? "transform 0.3s cubic-bezier(0.3, 0, 0.1, 1), width 0.3s cubic-bezier(0.3, 0, 0.1, 1)" : "none",
      });
      shown.current = true;
    };
    measure(true);
    let first = true;
    const observer = new ResizeObserver(() => {
      if (!first) measure(false);
      first = false;
    });
    observer.observe(root);
    return () => observer.disconnect();
  }, [active]);
  return { bar, pill };
}
