/** Rule 8.1: source, time and "not an official channel" on every hazard display. Text comes from the API. */
export function SumberMagma({ text, className = '', tone = 'light' }: { text: string; className?: string; tone?: 'light' | 'dark' }) {
  return (
    <p
      className={`border-l-2 pl-3 text-xs leading-relaxed ${tone === 'dark' ? 'border-white/30 text-ash' : 'border-line text-muted'} ${className}`}
      data-testid="sumber-magma"
    >
      {text}
    </p>
  )
}
