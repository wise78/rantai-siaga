// The generated service worker updates itself silently (skipWaiting + clientsClaim), but a page that was
// already open keeps running the old bundle, so one reload after a deploy still shows the old version.
// Reload once when a new worker takes over a page that already had one. A first visit has no controller yet,
// so it never reloads.
export function reloadWhenUpdated(sw: (EventTarget & { controller: unknown }) | undefined, reload: () => void) {
  if (!sw?.controller) return
  let reloaded = false
  sw.addEventListener('controllerchange', () => {
    if (reloaded) return
    reloaded = true
    reload()
  })
}
