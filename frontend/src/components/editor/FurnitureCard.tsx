'use client'

import { FurnitureItem } from '@/types'

interface Props {
  item: FurnitureItem
  onAdd: () => void
  isLoading: boolean
}

export default function FurnitureCard({ item, onAdd, isLoading }: Props) {
  return (
    <div
      className="flex-shrink-0 w-52 rounded-xl p-4 border flex flex-col gap-3"
      style={{ background: 'var(--bg-surface)', borderColor: 'var(--border)' }}
    >
      <div className="flex-1 flex flex-col gap-1">
        <p className="font-semibold text-sm leading-tight" style={{ color: 'var(--text-primary)' }}>
          {item.name}
        </p>
        <p className="text-xs leading-relaxed line-clamp-3" style={{ color: 'var(--text-secondary)' }}>
          {item.description}
        </p>
        <p className="text-xs italic line-clamp-2" style={{ color: 'var(--text-muted)' }}>
          {item.reason}
        </p>
      </div>

      <button
        onClick={onAdd}
        disabled={isLoading}
        className="w-full py-1.5 rounded-lg text-xs font-semibold transition-colors cursor-pointer"
        style={{
          background: isLoading ? 'var(--border)' : 'var(--green)',
          color: isLoading ? 'var(--text-muted)' : '#fff',
        }}
      >
        Add
      </button>
    </div>
  )
}
