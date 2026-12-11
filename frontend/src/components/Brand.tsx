import { Link } from 'react-router-dom'

export function Brand() {
  return (
    <Link to="/" className="flex items-center gap-2 font-extrabold tracking-tight text-ink">
      <img src="/icon.svg" alt="" width={28} height={28} className="rounded-md" />
      Rantai Siaga
    </Link>
  )
}

export function SiteHeader() {
  return (
    <header className="mx-auto flex max-w-6xl items-center justify-between px-5 py-4">
      <Brand />
      <nav className="flex gap-5 text-sm font-semibold">
        <Link className="text-muted hover:text-ink" to="/tentang">Tentang</Link>
        <Link className="text-primary" to="/bpbd">Masuk BPBD</Link>
      </nav>
    </header>
  )
}
