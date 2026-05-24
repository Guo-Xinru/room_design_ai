'use client'

interface Props {
  roomImage: File | null
}

export default function ImagePanel({ roomImage }: Props) {
  const roomPreview = roomImage ? URL.createObjectURL(roomImage) : null

  return (
    <div
      className="relative flex flex-col h-full items-center justify-center"
      style={{ background: 'var(--bg-muted)' }}
    >
      {roomPreview ? (
        <img
          src={roomPreview}
          alt="Your room"
          className="max-h-full max-w-full rounded-2xl object-contain p-6"
        />
      ) : (
        <div className="flex flex-col items-center gap-3 opacity-40">
          <svg width="64" height="64" viewBox="0 0 64 64" fill="none">
            <rect width="64" height="64" rx="16" fill="var(--border)" />
            <path d="M12 44L24 28l10 12 8-8 10 12" stroke="var(--text-muted)" strokeWidth="2" strokeLinejoin="round" />
            <circle cx="42" cy="22" r="5" fill="var(--text-muted)" />
          </svg>
          <p className="text-sm" style={{ color: 'var(--text-muted)' }}>
            Your room photo will appear here
          </p>
        </div>
      )}
    </div>
  )
}
