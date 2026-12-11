import { useEffect, useState } from 'react';
import LoginPanels from './LoginPanels.jsx';

/* Shown for ~1.2 s right after a successful login: the login page's panels slide apart like doors
   and the dashboard comes into focus behind them. */
export default function EnterDoors({ onDone }) {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    const raf = requestAnimationFrame(() => requestAnimationFrame(() => setOpen(true)));
    const t = setTimeout(onDone, 1300);
    return () => { cancelAnimationFrame(raf); clearTimeout(t); };
  }, [onDone]);
  return (
    <div className={`enter-doors ${open ? 'open' : ''}`}>
      <LoginPanels id="door" />
    </div>
  );
}
