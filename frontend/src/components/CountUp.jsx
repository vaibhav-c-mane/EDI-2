import { useEffect, useRef, useState } from 'react';

/** Animates a number from its previous value (0 on first mount) to `value`. */
export default function CountUp({ value, duration = 900, decimals = 0 }) {
  const target = Number(value) || 0;
  const [shown, setShown] = useState(0);
  const from = useRef(0);
  useEffect(() => {
    const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    if (reduce) { setShown(target); from.current = target; return undefined; }
    const start = performance.now(); const a = from.current;
    let raf;
    const tick = (now) => {
      const t = Math.min(1, (now - start) / duration);
      const eased = 1 - (1 - t) ** 3;
      setShown(a + (target - a) * eased);
      if (t < 1) raf = requestAnimationFrame(tick); else from.current = target;
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, duration]);
  return <>{shown.toFixed(decimals)}</>;
}
