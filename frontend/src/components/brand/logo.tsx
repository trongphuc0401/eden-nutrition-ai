/** Eden Nutrition mark: a ripe fruit slice with a garden leaf (Fresh Citrus visual style). One mark everywhere (sidebar, sign-in). */
export function LogoMark({ className = "size-9" }: { className?: string }) {
  return (
    <svg viewBox="0 0 64 64" fill="none" className={className} aria-hidden="true">
      <circle cx="32" cy="34" r="26" fill="var(--color-brand)" />
      <circle cx="32" cy="34" r="21" fill="var(--color-orange-soft)" />
      <path d="M32 16a18 18 0 0 1 11.4 4.1L32 34V16Z" fill="var(--color-peach)" />
      <path d="M45.8 22.6A18 18 0 0 1 50 34H32l13.8-11.4Z" fill="var(--color-brand)" opacity=".85" />
      <path d="M50 34a18 18 0 0 1-4.2 11.4L32 34h18Z" fill="var(--color-peach)" />
      <path d="M43.4 47.9A18 18 0 0 1 32 52V34l11.4 13.9Z" fill="var(--color-brand)" opacity=".85" />
      <path d="M32 52a18 18 0 0 1-11.4-4.1L32 34v18Z" fill="var(--color-peach)" />
      <path d="M18.2 45.4A18 18 0 0 1 14 34h18L18.2 45.4Z" fill="var(--color-brand)" opacity=".85" />
      <path d="M14 34a18 18 0 0 1 4.2-11.4L32 34H14Z" fill="var(--color-peach)" />
      <path d="M20.6 20.1A18 18 0 0 1 32 16v18L20.6 20.1Z" fill="var(--color-brand)" opacity=".85" />
      <circle cx="32" cy="34" r="3.5" fill="var(--color-cream)" />
      <path d="M36 12c2.5-5.5 8.5-8 14-7-1 5.5-4.5 10-10.5 10.5-1.5.1-2.8-.8-3.5-3.5Z" fill="var(--color-green)" />
      <path d="M36.5 12.5c4-2.5 7.5-4 11-5" stroke="var(--color-green-text)" strokeWidth="1.8" strokeLinecap="round" />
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
