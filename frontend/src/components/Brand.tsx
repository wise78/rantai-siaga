import { Link } from 'react-router-dom'

export function Brand({ tone = 'light' }: { tone?: 'light' | 'dark' }) {
  return (
    <Link to="/" className={`flex items-center gap-2 font-display text-xl font-bold tracking-tight ${tone === 'dark' ? 'text-white' : 'text-ink'}`}>
      <img src="/icon.svg" alt="" width={28} height={28} className="rounded-md" />
      Rantai Siaga
    </Link>
  )
}

export function SiteHeader({ tone = 'light' }: { tone?: 'light' | 'dark' }) {
  const dark = tone === 'dark'
  return (
    <header className="mx-auto flex max-w-6xl items-center justify-between px-5 py-4">
      <Brand tone={tone} />
      <nav className="flex gap-5 text-sm font-semibold">
        <Link className={dark ? 'text-ash hover:text-white' : 'text-muted hover:text-ink'} to="/tentang">Tentang</Link>
        <Link className={dark ? 'text-white' : 'text-primary'} to="/bpbd">Masuk BPBD</Link>
      </nav>
    </header>
  )
}
