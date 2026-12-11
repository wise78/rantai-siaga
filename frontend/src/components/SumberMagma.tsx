/** Rule 8.1: source, time and "not an official channel" on every hazard display. Text comes from the API. */
export function SumberMagma({ text, className = '' }: { text: string; className?: string }) {
  return (
    <p className={`text-xs leading-relaxed text-muted ${className}`} data-testid="sumber-magma">
      {text}
    </p>
  )
}
