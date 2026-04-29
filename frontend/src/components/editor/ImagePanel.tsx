'use client'

import { useState } from 'react'
import HistoryDrawer from './HistoryDrawer'

interface Props {
  roomImage: File | null
  imageResult: string | null
  imageHistory: string[]
  isLoading: boolean
  onGenerateImage: () => void
}

export default function ImagePanel({ roomImage, imageResult, imageHistory, isLoading, onGenerateImage }: Props) {
  const [drawerOpen, setDrawerOpen] = useState(false)
  const [activeResult, setActiveResult] = useState<string | null>(null)

  const displayed = activeResult ?? imageResult

  const roomPreview = roomImage ? URL.createObjectURL(roomImage) : null

  return (
    <div
      className="relative flex flex-col h-full"
      style={{ background: 'var(--bg-muted)' }}
    >
      {drawerOpen && (
        <HistoryDrawer
          history={imageHistory}
          onSelect={r => setActiveResult(r)}
          onClose={() => setDrawerOpen(false)}
        />
      )}

      {/* Main display */}
      <div className="flex-1 flex items-center justify-center overflow-hidden p-6">
        {displayed ? (
          displayed.startsWith('[PREVIEW]') ? (
            <div className="max-w-sm text-center px-6">
              <p className="text-xs font-semibold uppercase tracking-wider mb-3" style={{ color: 'var(--text-muted)' }}>
                Design Preview
              </p>
              <p
                className="text-sm italic leading-relaxed"
                style={{ color: 'var(--text-secondary)' }}
              >
                {displayed.replace('[PREVIEW]', '').trim()}
              </p>
            </div>
          ) : (
            <img
              src={displayed}
              alt="Generated design"
              className="max-h-full max-w-full rounded-2xl object-contain shadow-lg"
            />
          )
        ) : roomPreview ? (
          <img
            src={roomPreview}
            alt="Your room"
            className="max-h-full max-w-full rounded-2xl object-contain"
            style={{ opacity: 0.7 }}
          />
        ) : (
          <div className="flex flex-col items-center gap-3 opacity-40">
            <svg width="64" height="64" viewBox="0 0 64 64" fill="none">
              <rect width="64" height="64" rx="16" fill="var(--border)" />
              <path d="M12 44L24 28l10 12 8-8 10 12" stroke="var(--text-muted)" strokeWidth="2" strokeLinejoin="round" />
              <circle cx="42" cy="22" r="5" fill="var(--text-muted)" />
            </svg>
            <p className="text-sm" style={{ color: 'var(--text-muted)' }}>
              Your room design will appear here
            </p>
          </div>
        )}
      </div>

      {/* Bottom bar */}
      <div
        className="flex items-center justify-between px-5 py-3 border-t"
        style={{ borderColor: 'var(--border)', background: 'var(--bg-surface)' }}
      >
        <button
          onClick={() => setDrawerOpen(true)}
          className="text-sm px-3 py-1.5 rounded-lg cursor-pointer"
          style={{ color: 'var(--text-secondary)', background: 'var(--bg-muted)' }}
        >
          History ({imageHistory.length})
        </button>
        <button
          onClick={onGenerateImage}
          disabled={isLoading}
          className="text-sm px-4 py-1.5 rounded-lg font-semibold cursor-pointer transition-colors"
          style={{
            background: isLoading ? 'var(--border)' : 'var(--green)',
            color: isLoading ? 'var(--text-muted)' : '#fff',
          }}
        >
          {isLoading ? 'Generating…' : 'Generate Image'}
        </button>
      </div>
    </div>
  )
}
