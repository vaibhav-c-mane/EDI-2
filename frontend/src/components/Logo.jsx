import { useId } from 'react';

/* HRA brand mark: four rounded arms (resources flowing out to every hospital)
   around a central node, on a teal → blue → violet squircle. */
export function LogoMark({ size = 36, mono = false }) {
  const id = useId().replace(/:/g, '');
  return (
    <svg className="logo-mark" width={size} height={size} viewBox="0 0 64 64" aria-hidden="true">
      <defs>
        <linearGradient id={`lg${id}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#1fbf9a" />
          <stop offset="0.55" stopColor="#2f7cf6" />
          <stop offset="1" stopColor="#7a5cf5" />
        </linearGradient>
        <radialGradient id={`lh${id}`} cx="0.3" cy="0.2" r="0.8">
          <stop offset="0" stopColor="#fff" stopOpacity="0.45" />
          <stop offset="0.6" stopColor="#fff" stopOpacity="0" />
        </radialGradient>
      </defs>
      <rect width="64" height="64" rx="18" fill={mono ? '#fff' : `url(#lg${id})`} />
      {!mono && <rect width="64" height="64" rx="18" fill={`url(#lh${id})`} />}
      <g fill={mono ? '#171717' : '#fff'} className="logo-arms">
        <rect x="27" y="11" width="10" height="15" rx="5" />
        <rect x="27" y="38" width="10" height="15" rx="5" />
        <rect x="11" y="27" width="15" height="10" rx="5" />
        <rect x="38" y="27" width="15" height="10" rx="5" />
      </g>
      <circle className="logo-core" cx="32" cy="32" r="4.5" fill={mono ? '#171717' : '#fff'} />
    </svg>
  );
}

export default function Logo({ sub = true, light = false }) {
  return (
    <span className={`logo ${light ? 'light' : ''}`}>
      <LogoMark />
      <span className="logo-text">
        <span className="logo-word">HRA<span className="logo-dot">.</span></span>
        {sub && <span className="logo-sub">Healthcare Resource Allocation</span>}
      </span>
    </span>
  );
}
