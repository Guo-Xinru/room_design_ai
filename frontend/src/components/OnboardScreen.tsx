'use client'

import { useRef, useState } from 'react'
import {
  CATEGORIES,
  COLOURS,
  STYLES,
  BUDGET_TIERS,
  buildQuery,
  CategoryPreset,
} from '@/lib/onboardPresets'

interface Props {
  onBack: () => void
  onContinue: (image: File | null, query: string) => void
}

export default function OnboardScreen({ onBack, onContinue }: Props) {
  const [image, setImage] = useState<File | null>(null)
  const [preview, setPreview] = useState<string | null>(null)
  const fileRef = useRef<HTMLInputElement>(null)

  // Step 2 — required category (or the experimental Custom free-text path).
  const [category, setCategory] = useState<CategoryPreset | null>(null)
  const [isCustom, setIsCustom] = useState(false)
  const [customText, setCustomText] = useState('')

  // Refine — all optional, default "Any" (null).
  const [colour, setColour] = useState<string | null>(null)
  const [style, setStyle] = useState<string | null>(null)
  const [tier, setTier] = useState<number | null>(null)
  const [manualBudget, setManualBudget] = useState('')

  function handleFile(file: File) {
    setImage(file)
    setPreview(URL.createObjectURL(file))
  }

  function pickCategory(cat: CategoryPreset) {
    setCategory(cat)
    setIsCustom(false)
  }

  function pickCustom() {
    setIsCustom(true)
    setCategory(null)
  }

  // Budget tiers and the manual box are mutually exclusive: selecting one
  // clears the other, so exactly one price value is ever in effect.
  function pickTier(value: number) {
    setTier(value)
    setManualBudget('')
  }

  function pickAnyBudget() {
    setTier(null)
    setManualBudget('')
  }

  function changeManualBudget(raw: string) {
    // Digits only — "$100" / "一百" / "abc" are filtered to "" (= no budget).
    const digits = raw.replace(/[^0-9]/g, '')
    setManualBudget(digits)
    if (digits) setTier(null)
  }

  const manualNum = manualBudget === '' ? null : parseInt(manualBudget, 10)
  const budget = manualNum != null ? manualNum : tier

  const selection = {
    categoryNoun: isCustom ? null : category?.noun ?? null,
    colour,
    style,
    budget,
    custom: isCustom,
    customText,
  }
  const query = buildQuery(selection)

  const canContinue = isCustom ? customText.trim().length > 0 : category !== null

  const chipStyle = (active: boolean) => ({
    background: active ? 'var(--green-light)' : 'var(--bg-surface)',
    borderColor: active ? 'var(--green-border)' : 'var(--border)',
    color: active ? 'var(--green-text)' : 'var(--text-primary)',
  })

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
          Upload a photo and pick what you need to get started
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

        {/* Step 2: What do you need? (required, anchors retrieval) */}
        <div className="mb-8">
          <p className="text-xs font-semibold uppercase tracking-wider mb-3" style={{ color: 'var(--text-muted)' }}>
            Step 2 — What do you need?
          </p>
          <div className="grid grid-cols-4 gap-2.5">
            {CATEGORIES.map(cat => {
              const active = !isCustom && category?.label === cat.label
              return (
                <button
                  key={cat.label}
                  onClick={() => pickCategory(cat)}
                  className="rounded-xl px-3 py-3 text-sm font-semibold transition-all cursor-pointer border text-center"
                  style={chipStyle(active)}
                >
                  {cat.label}
                </button>
              )
            })}
            <button
              onClick={pickCustom}
              className="rounded-xl px-3 py-3 text-sm font-semibold transition-all cursor-pointer border text-center col-span-2"
              style={chipStyle(isCustom)}
            >
              Custom
              <span className="ml-1 font-normal" style={{ fontSize: '0.65rem', color: isCustom ? 'var(--green)' : 'var(--text-muted)' }}>
                experimental
              </span>
            </button>
          </div>

          {isCustom && (
            <div className="mt-3">
              <textarea
                value={customText}
                onChange={e => setCustomText(e.target.value)}
                placeholder="Describe what you're looking for…"
                rows={3}
                className="w-full rounded-xl px-4 py-3 text-sm resize-none outline-none border"
                style={{ background: 'var(--bg-input)', borderColor: 'var(--border-input)', color: 'var(--text-primary)' }}
              />
              <p className="text-xs mt-1.5" style={{ color: 'var(--text-muted)' }}>
                Free-form input is experimental — the local model may not return a structured result for a vague request. Anchoring on a category above is more reliable.
              </p>
            </div>
          )}
        </div>

        {/* Refine — all optional. Hidden for Custom (raw text is sent as-is). */}
        {!isCustom && category && (
          <div className="mb-8 flex flex-col gap-5">
            <p className="text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>
              Refine — all optional
            </p>

            {/* Colour */}
            <div>
              <p className="text-xs mb-2" style={{ color: 'var(--text-secondary)' }}>Colour</p>
              <div className="flex flex-wrap gap-2">
                <RefineChip label="Any" active={colour === null} onClick={() => setColour(null)} />
                {COLOURS.map(c => (
                  <RefineChip key={c} label={c} capitalize active={colour === c} onClick={() => setColour(c)} />
                ))}
              </div>
            </div>

            {/* Style */}
            <div>
              <p className="text-xs mb-2" style={{ color: 'var(--text-secondary)' }}>Style</p>
              <div className="flex flex-wrap gap-2">
                <RefineChip label="Any" active={style === null} onClick={() => setStyle(null)} />
                {STYLES.map(s => (
                  <RefineChip key={s} label={s} active={style === s} onClick={() => setStyle(s)} />
                ))}
              </div>
            </div>

            {/* Budget */}
            <div>
              <p className="text-xs mb-2" style={{ color: 'var(--text-secondary)' }}>Budget</p>
              <div className="flex flex-wrap gap-2 items-center">
                {BUDGET_TIERS.map(t => (
                  <RefineChip key={t.value} label={t.label} active={tier === t.value} onClick={() => pickTier(t.value)} />
                ))}
                <RefineChip label="Any" active={tier === null && manualBudget === ''} onClick={pickAnyBudget} />
                <span className="text-xs mx-1" style={{ color: 'var(--text-muted)' }}>or under $</span>
                <input
                  value={manualBudget}
                  onChange={e => changeManualBudget(e.target.value)}
                  inputMode="numeric"
                  placeholder="e.g. 500"
                  className="w-24 rounded-lg px-3 py-1.5 text-sm outline-none border"
                  style={{ background: 'var(--bg-input)', borderColor: 'var(--border-input)', color: 'var(--text-primary)' }}
                />
              </div>
            </div>
          </div>
        )}

        {/* Query preview — updates on every change */}
        <div
          className="mb-6 rounded-xl px-4 py-3"
          style={{ background: 'var(--bg-muted)', border: '1px solid var(--border)' }}
        >
          <p className="text-xs mb-1" style={{ color: 'var(--text-muted)' }}>Your search</p>
          <p className="text-sm font-medium" style={{ color: query ? 'var(--text-primary)' : 'var(--text-placeholder)' }}>
            {query ? `→ ${query}` : 'Pick a category (or use Custom) to build your search'}
          </p>
        </div>

        {/* Continue */}
        <button
          onClick={() => canContinue && onContinue(image, query)}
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

function RefineChip({
  label,
  active,
  onClick,
  capitalize,
}: {
  label: string
  active: boolean
  onClick: () => void
  capitalize?: boolean
}) {
  return (
    <button
      onClick={onClick}
      className="rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors cursor-pointer border"
      style={{
        background: active ? 'var(--green)' : 'var(--bg-surface)',
        borderColor: active ? 'var(--green)' : 'var(--border)',
        color: active ? '#fff' : 'var(--text-secondary)',
        textTransform: capitalize ? 'capitalize' : 'none',
      }}
    >
      {label}
    </button>
  )
}
