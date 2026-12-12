/** Live updates from /api/stream. Calls onEvent for every server event; reconnects automatically. */
export function subscribe(drillRunId: number | null, onEvent: (topic: string, data: unknown) => void): () => void {
  const source = new EventSource(`/api/stream?drill_run_id=${drillRunId ?? 0}`, { withCredentials: true })
  const handler = (e: MessageEvent) => {
    try {
      onEvent(e.type, JSON.parse(e.data))
    } catch {
      onEvent(e.type, null)
    }
  }
  for (const topic of ['event', 'alert', 'delivery', 'escalation', 'telepon', 'call']) source.addEventListener(topic, handler)
  return () => source.close()
}
