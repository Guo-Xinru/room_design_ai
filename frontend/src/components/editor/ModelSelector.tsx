'use client'

import { ModelInfo } from '@/types'

interface Props {
  models: ModelInfo[]
  selectedId: string | null
  onSelect: (id: string) => void
  disabled?: boolean
}

/**
 * Segmented control over the models from GET /models. Available models are
 * selectable; unavailable ones (e.g. Claude with no API credit) render greyed
 * out and non-clickable, showing their reason on hover — visible as a baseline,
 * never hidden. Renders whatever the backend returns; no model names are
 * hardcoded here.
 */
export default function ModelSelector({ models, selectedId, onSelect, disabled }: Props) {
  return (
    <div
      className="inline-flex rounded-xl p-0.5 gap-0.5"
      style={{ background: 'var(--bg-muted)', border: '1px solid var(--border)' }}
      role="group"
      aria-label="Conversation model"
    >
      {models.map(m => {
        const isSelected = m.id === selectedId
        const clickable = m.available && !disabled
        return (
          <button
            key={m.id}
            type="button"
            onClick={() => clickable && onSelect(m.id)}
            disabled={!clickable}
            aria-pressed={isSelected}
            title={m.available ? m.label : m.reason ?? `${m.label} unavailable`}
            className="px-3 py-1.5 rounded-[10px] text-xs font-semibold transition-colors whitespace-nowrap"
            style={{
              background: isSelected ? 'var(--green)' : 'transparent',
              color: isSelected
                ? '#fff'
                : m.available
                  ? 'var(--text-secondary)'
                  : 'var(--text-muted)',
              cursor: clickable ? 'pointer' : 'not-allowed',
              opacity: m.available ? 1 : 0.55,
            }}
          >
            {m.label}
            {!m.available && (
              <span className="ml-1" style={{ fontSize: '0.65rem' }}>
                · unavailable
              </span>
            )}
          </button>
        )
      })}
    </div>
  )
}
