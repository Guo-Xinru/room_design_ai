'use client'

import { FurnitureItem } from '@/types'

const CATEGORY_ICONS: Record<string, string> = {
  Sofas: '🛋️',
  'Bar furniture': '🪑',
  Beds: '🛏️',
  Tables: '🪵',
  Storage: '🗄️',
  Lighting: '💡',
  Rugs: '🟫',
  default: '🪴',
}

interface Props {
  item: FurnitureItem
}

export default function FurnitureCard({ item }: Props) {
  const icon = CATEGORY_ICONS[item.category] ?? CATEGORY_ICONS.default

  return (
    <div
      className="flex-shrink-0 w-44 rounded-xl p-3 border flex flex-col gap-2"
      style={{ background: 'var(--bg-surface)', borderColor: 'var(--border)' }}
    >
      {/* Icon */}
      <div
        className="w-full h-20 rounded-lg flex items-center justify-center text-3xl"
        style={{ background: 'var(--bg-muted)' }}
      >
        {icon}
      </div>

      {/* Info */}
      <div className="flex-1">
        {item.link ? (
          <a
            href={item.link}
            target="_blank"
            rel="noopener noreferrer"
            className="font-semibold text-sm leading-tight hover:underline"
            style={{ color: 'var(--green-text)' }}
          >
            {item.name}
          </a>
        ) : (
          <p className="font-semibold text-sm leading-tight" style={{ color: 'var(--text-primary)' }}>
            {item.name}
          </p>
        )}
        <p
          className="text-xs mt-0.5 line-clamp-2"
          style={{ color: 'var(--text-secondary)' }}
        >
          {item.short_description}
        </p>
      </div>

      {/* Price + Add */}
      <div className="flex items-center justify-between">
        <span className="text-sm font-bold" style={{ color: 'var(--green)' }}>
          ${item.price}
        </span>
        <button
          className="text-xs px-2 py-1 rounded-lg font-medium cursor-pointer"
          style={{ background: 'var(--green-light)', color: 'var(--green-text)' }}
        >
          + Add
        </button>
      </div>
    </div>
  )
}
