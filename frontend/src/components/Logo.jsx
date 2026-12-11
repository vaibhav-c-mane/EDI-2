// HRA logo: black disc, white rounded cross, red tilted orbit ring.
// The back half of the ring sits behind the cross, the front half passes in front of it.
export default function Logo({ size = 34, className }) {
  return (
    <svg className={className} width={size} height={size} viewBox="0 0 48 48" aria-hidden="true" focusable="false">
      <circle cx="24" cy="24" r="24" fill="#111" />
      <g transform="rotate(-28 24 24)">
        <path d="M6.5 24a17.5 6.6 0 0 1 35 0" fill="none" stroke="#ef4045" strokeWidth="2.4" />
      </g>
      <rect x="19.5" y="10" width="9" height="28" rx="4.5" fill="#fff" />
      <rect x="10" y="19.5" width="28" height="9" rx="4.5" fill="#fff" />
      <g transform="rotate(-28 24 24)">
        <path d="M41.5 24a17.5 6.6 0 0 1-35 0" fill="none" stroke="#111" strokeWidth="5" />
        <path d="M41.5 24a17.5 6.6 0 0 1-35 0" fill="none" stroke="#ef4045" strokeWidth="2.4" />
      </g>
    </svg>
  );
}
