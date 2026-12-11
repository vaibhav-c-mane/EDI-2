/* The split "door" panels of the login page (peach left, orange/red right, white lines between).
   Used by the login page and by the enter animation that opens them like doors onto the dashboard. */
export default function LoginPanels({ id = 'lp', className = '' }) {
  return (
    <div className={`lp-frame ${className}`} aria-hidden="true">
      <div className="lp-door lp-left">
        <svg viewBox="0 0 1420 826" preserveAspectRatio="none">
          <defs>
            <linearGradient id={`${id}-g0`} x1="0" y1="0" x2="1" y2="1">
              <stop offset="0" stopColor="#f6e7dc" /><stop offset=".55" stopColor="#efe3ea" /><stop offset="1" stopColor="#f6e5d6" />
            </linearGradient>
          </defs>
          <polygon points="0,0 752,0 772,330 459,826 0,826" fill={`url(#${id}-g0)`} />
        </svg>
      </div>
      <div className="lp-door lp-right">
        <svg viewBox="0 0 1420 826" preserveAspectRatio="none">
          <defs>
            <linearGradient id={`${id}-g1`} x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#f7c99a" /><stop offset="1" stopColor="#f6a35a" /></linearGradient>
            <linearGradient id={`${id}-g2`} x1="0" y1="0" x2="1" y2=".3"><stop offset="0" stopColor="#f6a050" /><stop offset=".6" stopColor="#f2711e" /><stop offset="1" stopColor="#d81f26" /></linearGradient>
            <linearGradient id={`${id}-g3`} x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#f8d9b5" /><stop offset="1" stopColor="#f4a24b" /></linearGradient>
          </defs>
          <polygon points="747,0 1090,0 1000,440 767,330" fill={`url(#${id}-g1)`} />
          <polygon points="1090,0 1420,0 1420,826 1200,826 1000,440" fill={`url(#${id}-g2)`} />
          <polygon points="767,330 1000,440 1200,826 454,826" fill={`url(#${id}-g3)`} />
          <g fill="none" stroke="#fff" strokeWidth="9" strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke">
            <path d="M747,0 L767,330 L454,826" /><path d="M767,330 L1000,440 L1200,826" /><path d="M1090,0 L1000,440" />
          </g>
        </svg>
      </div>
    </div>
  );
}
