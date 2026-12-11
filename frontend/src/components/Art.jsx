/* Abstract background art for the dashboard hero and the login screen:
   soft colour fields, thin orbit rings and a pulse line. Pure CSS/SVG, no images. */
export default function Art({ dark = false }) {
  const stroke = dark ? 'rgba(255,255,255,0.14)' : 'rgba(16,16,16,0.08)';
  const pulse = dark ? 'rgba(255,255,255,0.55)' : 'rgba(16,16,16,0.22)';
  return (
    <div className="art-layer" aria-hidden="true">
      <span className="blob b1" />
      <span className="blob b2" />
      <span className="blob b3" />
      <span className="blob b4" />
      <svg viewBox="0 0 600 600" preserveAspectRatio="xMidYMid slice">
        <g fill="none" stroke={stroke} strokeWidth="1">
          <circle cx="300" cy="330" r="120" />
          <circle cx="300" cy="330" r="185" strokeDasharray="2 6" />
          <circle cx="300" cy="330" r="255" />
          <ellipse cx="300" cy="330" rx="290" ry="110" transform="rotate(-18 300 330)" strokeDasharray="1 5" />
        </g>
        <path d="M0 360 H170 l16 -34 l18 70 l20 -118 l20 132 l16 -50 H600" fill="none" stroke={pulse} strokeWidth="1.4"
          strokeLinejoin="round" strokeLinecap="round" />
        <circle cx="244" cy="278" r="3.5" fill={pulse} />
      </svg>
      <span className="grain" />
    </div>
  );
}
