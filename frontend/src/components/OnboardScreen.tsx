'use client'

import { useRef, useState } from 'react'
import { StyleOption } from '@/types'

const STYLES: StyleOption[] = ['Scandinavian', 'Modern', 'Industrial', 'Japandi', 'Bohemian', 'Custom']

const STYLE_DESC: Record<StyleOption, string> = {
  Scandinavian: 'Clean lines, natural materials',
  Modern: 'Minimalist, sleek surfaces',
  Industrial: 'Exposed materials, metal accents',
  Japandi: 'Japanese minimalism meets Scandinavian warmth',
  Bohemian: 'Eclectic, colorful, layered textures',
  Custom: 'Describe your own vision',
}

interface Props {
  onBack: () => void
  onContinue: (image: File | null, style: StyleOption, customText: string) => void
}

export default function OnboardScreen({ onBack, onContinue }: Props) {
  const [image, setImage] = useState<File | null>(null)
  const [preview, setPreview] = useState<string | null>(null)
  const [style, setStyle] = useState<StyleOption | null>(null)
  const [customText, setCustomText] = useState('')
  const fileRef = useRef<HTMLInputElement>(null)

  function handleFile(file: File) {
    setImage(file)
    setPreview(URL.createObjectURL(file))
  }

  const canContinue = style !== null && (style !== 'Custom' || customText.trim().length > 0)

  return (
    <div className="min-h-screen flex flex-col items-center justify-center px-4 py-12" style={{ background: 'var(--bg-page)' }}>
      <div className="w-full max-w-xl">
        {/* Header */}
        <button
          onClick={onBack}
          className="mb-6 flex items-center gap-1 text-sm cursor-pointer"
          style={{ color: 'var(--text-secondary)' }}
        >
          ← Back
        </button>
        <h2 className="text-2xl font-bold mb-1" style={{ color: 'var(--text-primary)' }}>
          Set up your room
        </h2>
        <p className="text-sm mb-8" style={{ color: 'var(--text-secondary)' }}>
          Upload a photo and pick a style to get started
        </p>

        {/* Step 1: Upload */}
        <div className="mb-8">
          <p className="text-xs font-semibold uppercase tracking-wider mb-3" style={{ color: 'var(--text-muted)' }}>
            Step 1 — Room photo (optional)
          </p>
          <div
            onClick={() => fileRef.current?.click()}
            onDragOver={e => e.preventDefault()}
            onDrop={e => { e.preventDefault(); const f = e.dataTransfer.files[0]; if (f) handleFile(f) }}
            className="rounded-xl border-2 border-dashed flex items-center justify-center cursor-pointer transition-colors overflow-hidden"
            style={{ borderColor: 'var(--border-input)', background: 'var(--bg-surface)', minHeight: 140 }}
          >
            {preview ? (
              <img src={preview} alt="Room preview" className="w-full h-40 object-cover" />
            ) : (
              <div className="flex flex-col items-center gap-2 py-8">
                <svg width="32" height="32" viewBox="0 0 32 32" fill="none">
                  <rect width="32" height="32" rx="8" fill="var(--green-light)" />
                  <path d="M16 10v12M10 16h12" stroke="var(--green)" strokeWidth="2" strokeLinecap="round" />
                </svg>
                <span className="text-sm" style={{ color: 'var(--text-muted)' }}>
                  Click or drag to upload
                </span>
              </div>
            )}
          </div>
          <input ref={fileRef} type="file" accept="image/*" hidden onChange={e => { const f = e.target.files?.[0]; if (f) handleFile(f) }} />
        </div>

        {/* Step 2: Style */}
        <div className="mb-8">
          <p className="text-xs font-semibold uppercase tracking-wider mb-3" style={{ color: 'var(--text-muted)' }}>
            Step 2 — Design style
          </p>
          <div className="grid grid-cols-3 gap-3">
            {STYLES.map(s => (
              <button
                key={s}
                onClick={() => setStyle(s)}
                className="rounded-xl p-3 text-left transition-all cursor-pointer border"
                style={{
                  background: style === s ? 'var(--green-light)' : 'var(--bg-surface)',
                  borderColor: style === s ? 'var(--green-border)' : 'var(--border)',
                  color: style === s ? 'var(--green-text)' : 'var(--text-primary)',
                }}
              >
                <div className="font-semibold text-sm">{s}</div>
                <div className="text-xs mt-0.5" style={{ color: style === s ? 'var(--green)' : 'var(--text-muted)' }}>
                  {STYLE_DESC[s]}
                </div>
              </button>
            ))}
          </div>

          {style === 'Custom' && (
            <textarea
              value={customText}
              onChange={e => setCustomText(e.target.value)}
              placeholder="Describe your style vision…"
              rows={3}
              className="mt-3 w-full rounded-xl px-4 py-3 text-sm resize-none outline-none border"
              style={{
                background: 'var(--bg-input)',
                borderColor: 'var(--border-input)',
                color: 'var(--text-primary)',
              }}
            />
          )}
        </div>

        {/* Continue */}
        <button
          onClick={() => canContinue && onContinue(image, style!, customText)}
          disabled={!canContinue}
          className="w-full py-3 rounded-xl font-semibold text-sm transition-colors cursor-pointer"
          style={{
            background: canContinue ? 'var(--green)' : 'var(--border)',
            color: canContinue ? '#fff' : 'var(--text-muted)',
          }}
        >
          Continue →
        </button>
      </div>
    </div>
  )
}
