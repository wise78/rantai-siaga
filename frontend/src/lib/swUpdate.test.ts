import { describe, expect, it, vi } from 'vitest'
import { reloadWhenUpdated } from './swUpdate'

// A stand-in for navigator.serviceWorker: an event target with a `controller`.
const container = (controller: object | null) => Object.assign(new EventTarget(), { controller })
const takeover = (sw: EventTarget) => sw.dispatchEvent(new Event('controllerchange'))

describe('reloadWhenUpdated', () => {
  it('reloads an open page once when a newer version takes over', () => {
    const sw = container({})
    const reload = vi.fn()
    reloadWhenUpdated(sw, reload)
    takeover(sw)
    takeover(sw)
    expect(reload).toHaveBeenCalledTimes(1)
  })

  it('does not reload on the first visit, when the page had no service worker yet', () => {
    const sw = container(null)
    const reload = vi.fn()
    reloadWhenUpdated(sw, reload)
    takeover(sw)
    expect(reload).not.toHaveBeenCalled()
  })

  it('does nothing where service workers are not supported', () => {
    expect(() => reloadWhenUpdated(undefined, vi.fn())).not.toThrow()
  })
})
