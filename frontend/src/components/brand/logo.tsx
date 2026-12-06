/**
 * Eden Nutrition mark (Citrus Grove palette): citrus slice + two-tone garden leaf + AI sparkle.
 * Paths mirror scripts/generate-brand.mjs → public/brand/eden-mark.svg; regenerate there, then copy here.
 */
const MARK = {
  grove: "#16332B",
  citrus: "#FF8A3D",
  lime: "#C9E86A",
  cream: "#FFF7EA",
};

export function LogoMark({ className = "size-9" }: { className?: string }) {
  return (
    <svg viewBox="0 0 64 64" fill="none" className={className} aria-hidden="true">
      <path fill={MARK.citrus} fillRule="evenodd" d="M6 36A24 24 0 1 0 54 36A24 24 0 1 0 6 36ZM9.5 36A20.5 20.5 0 1 1 50.5 36A20.5 20.5 0 1 1 9.5 36Z" />
      <circle cx="30" cy="36" r="20.5" fill={MARK.cream} />
      <path fill={MARK.citrus} d="M31.7 34.3L37.94 20.41A17.5 17.5 0 0 1 45.59 28.06ZM32.4 36L46.64 30.59A17.5 17.5 0 0 1 46.64 41.41ZM31.7 37.7L45.59 43.94A17.5 17.5 0 0 1 37.94 51.59ZM30 38.4L35.41 52.64A17.5 17.5 0 0 1 24.59 52.64ZM28.3 37.7L22.06 51.59A17.5 17.5 0 0 1 14.41 43.94ZM27.6 36L13.36 41.41A17.5 17.5 0 0 1 13.36 30.59ZM28.3 34.3L14.41 28.06A17.5 17.5 0 0 1 22.06 20.41ZM30 33.6L24.59 19.36A17.5 17.5 0 0 1 35.41 19.36Z" />
      <path fill={MARK.lime} d="M35.4 11.6C37.5 3.6 46 -0.4 57.4 1.2Z" />
      <path fill={MARK.grove} d="M36.8 14.4L58.8 4C57.6 13.6 48.8 18.8 36.8 14.4Z" />
      <path fill={MARK.citrus} d="M11 3.5Q12.1 9.9 18.5 11Q12.1 12.1 11 18.5Q9.9 12.1 3.5 11Q9.9 9.9 11 3.5Z" />
    </svg>
  );
}

export function Logo({ subtitle = true }: { subtitle?: boolean }) {
  return (
    <span className="flex items-center gap-3">
      <LogoMark />
      <span className="text-left">
        <strong className="block text-lg leading-tight text-strong">Eden Nutrition</strong>
        {subtitle && <span className="block text-xs text-muted">Sinh tố AI theo mùa</span>}
      </span>
    </span>
  );
}
