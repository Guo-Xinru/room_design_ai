'use client'

interface Props {
  history: string[]
  onSelect: (result: string) => void
  onClose: () => void
}

export default function HistoryDrawer({ history, onSelect, onClose }: Props) {
  return (
    <>
      {/* Backdrop */}
      <div
        className="absolute inset-0 z-10"
        style={{ background: 'rgba(0,0,0,0.15)' }}
        onClick={onClose}
      />

      {/* Drawer */}
      <div
        className="absolute left-0 top-0 h-full w-64 z-20 flex flex-col shadow-xl"
        style={{ background: 'var(--bg-surface)', borderRight: '1px solid var(--border)' }}
      >
        <div
          className="flex items-center justify-between px-4 py-3 border-b"
          style={{ borderColor: 'var(--border)' }}
        >
          <span className="font-semibold text-sm" style={{ color: 'var(--text-primary)' }}>
            Image History
          </span>
          <button
            onClick={onClose}
            className="text-lg leading-none cursor-pointer"
            style={{ color: 'var(--text-muted)' }}
          >
            ×
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-3 flex flex-col gap-3">
          {history.length === 0 ? (
            <p className="text-xs text-center mt-8" style={{ color: 'var(--text-muted)' }}>
              No images yet
            </p>
          ) : (
            history.map((result, i) => (
              <button
                key={i}
                onClick={() => { onSelect(result); onClose() }}
                className="w-full rounded-xl overflow-hidden border text-left cursor-pointer"
                style={{ borderColor: 'var(--border)' }}
              >
                {result.startsWith('[PREVIEW]') ? (
                  <div
                    className="p-3 text-xs italic leading-relaxed line-clamp-4"
                    style={{ background: 'var(--bg-muted)', color: 'var(--text-secondary)' }}
                  >
                    {result.replace('[PREVIEW]', '').trim()}
                  </div>
                ) : (
                  <img src={result} alt={`History ${i + 1}`} className="w-full h-24 object-cover" />
                )}
              </button>
            ))
          )}
        </div>
      </div>
    </>
  )
}
