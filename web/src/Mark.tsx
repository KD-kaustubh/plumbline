/** Plumbline mark: a plumb bob on its line. */
export function Mark({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true">
      <line x1="16" y1="1" x2="16" y2="11" stroke="currentColor" strokeWidth="2" />
      <path d="M10 11h12l-6 19z" fill="#FFD400" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" />
    </svg>
  );
}
