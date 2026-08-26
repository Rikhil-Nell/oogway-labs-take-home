type Props = { size?: number; className?: string };

// Soundwave "pulse" mark — an equalizer of bars inside a soft ring.
// No glyphs / letters, so it never reads as a boxed character.
export default function LennyMark({ size = 34, className }: Props) {
  const id = "lenny-mark-grad";
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 48 48"
      fill="none"
      className={className}
      aria-hidden="true"
      role="img"
    >
      <defs>
        <linearGradient id={id} x1="8" y1="6" x2="40" y2="42" gradientUnits="userSpaceOnUse">
          <stop stopColor="#ff5a5f" />
          <stop offset="0.55" stopColor="#e11d48" />
          <stop offset="1" stopColor="#7f1d1d" />
        </linearGradient>
      </defs>
      <circle cx="24" cy="24" r="21" stroke={`url(#${id})`} strokeWidth="2" opacity="0.35" />
      <g fill={`url(#${id})`}>
        <rect x="13" y="20" width="4" height="8" rx="2" />
        <rect x="20" y="14" width="4" height="20" rx="2" />
        <rect x="27" y="10" width="4" height="28" rx="2" />
        <rect x="34" y="18" width="4" height="12" rx="2" />
      </g>
    </svg>
  );
}
