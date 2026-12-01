export function LogoMark({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden className="logo__mark">
      <rect width="32" height="32" rx="8" fill="var(--pine)" />
      <path d="M9 9.5h9.5a4.5 4.5 0 0 1 4.5 4.5v8.5H13.5A4.5 4.5 0 0 1 9 18z" fill="#fff" />
      <rect x="12" y="13" width="8" height="2.4" rx="1.2" fill="var(--marker)" />
      <rect x="12" y="17" width="5.5" height="2.4" rx="1.2" fill="var(--pine)" opacity=".35" />
    </svg>
  );
}

export function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <span className="logo">
      <LogoMark />
      {!compact && <span className="logo__text">Knowledge Hub</span>}
    </span>
  );
}
