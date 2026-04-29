'use client'

interface Props {
  onStart: () => void
}

export default function LandingScreen({ onStart }: Props) {
  return (
    <div
      className="min-h-screen flex flex-col items-center justify-center gap-8 px-4"
      style={{ background: 'var(--bg-page)' }}
    >
      {/* Logo */}
      <div
        className="w-20 h-20 rounded-2xl flex items-center justify-center"
        style={{ background: 'var(--green-light)' }}
      >
        <svg width="40" height="40" viewBox="0 0 40 40" fill="none">
          <path
            d="M20 6L4 18V36h10V26h12v10h10V18L20 6z"
            fill="var(--green)"
          />
          <rect x="16" y="26" width="8" height="10" rx="1" fill="var(--green-dark)" />
        </svg>
      </div>

      {/* Title */}
      <div className="text-center">
        <h1 className="text-5xl font-bold tracking-tight" style={{ color: 'var(--text-primary)' }}>
          Room<span style={{ color: 'var(--green)' }}>Design</span>AI
        </h1>
        <p className="mt-3 text-lg" style={{ color: 'var(--text-secondary)' }}>
          Transform your space with AI-powered interior design
        </p>
      </div>

      {/* CTA */}
      <button
        onClick={onStart}
        className="px-8 py-3 rounded-xl text-base font-semibold transition-colors cursor-pointer"
        style={{
          background: 'var(--green)',
          color: '#fff',
        }}
        onMouseEnter={e => (e.currentTarget.style.background = 'var(--green-dark)')}
        onMouseLeave={e => (e.currentTarget.style.background = 'var(--green)')}
      >
        Start Designing
      </button>
    </div>
  )
}
