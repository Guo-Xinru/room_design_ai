'use client'

import { useEffect, useRef, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import { FurnitureItem, Message, ModelInfo } from '@/types'
import FurnitureCard from './FurnitureCard'
import ModelSelector from './ModelSelector'

interface Props {
  messages: Message[]
  isLoading: boolean
  models: ModelInfo[]
  selectedModel: string | null
  modelsLoading: boolean
  modelsError: boolean
  hasMessages: boolean
  onSelectModel: (id: string) => void
  onSend: (text: string) => void
  onAddFurniture: (item: FurnitureItem, imagePrompt: string) => void
}

export default function ChatPanel({
  messages,
  isLoading,
  models,
  selectedModel,
  modelsLoading,
  modelsError,
  hasMessages,
  onSelectModel,
  onSend,
  onAddFurniture,
}: Props) {
  const [input, setInput] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)

  const noModelAvailable = !modelsLoading && !modelsError && !models.some(m => m.available)
  const inputDisabled = isLoading || modelsError || noModelAvailable

  function labelFor(id: string | null | undefined): string | null {
    if (!id) return null
    return models.find(m => m.id === id)?.label ?? id
  }

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, isLoading])

  function handleSelectModel(id: string) {
    if (id === selectedModel) return
    // Switching starts a new conversation; confirm only when there's history
    // to discard.
    if (hasMessages && !window.confirm('Switching models will start a new conversation. Continue?')) {
      return
    }
    onSelectModel(id)
  }

  function handleSend() {
    const text = input.trim()
    if (!text || inputDisabled) return
    setInput('')
    onSend(text)
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  return (
    <div
      className="flex flex-col h-full"
      style={{ background: 'var(--bg-surface)', borderLeft: '1px solid var(--border)' }}
    >
      {/* Header */}
      <div className="px-5 py-4 border-b flex flex-col gap-3" style={{ borderColor: 'var(--border)' }}>
        <h2 className="font-semibold text-sm" style={{ color: 'var(--text-primary)' }}>
          Design Assistant
        </h2>
        {modelsError ? (
          <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
            Can&apos;t reach the API server. Start the backend and refresh.
          </p>
        ) : modelsLoading ? (
          <p className="text-xs" style={{ color: 'var(--text-muted)' }}>Loading models…</p>
        ) : (
          <div className="flex items-center gap-2 flex-wrap">
            <ModelSelector models={models} selectedId={selectedModel} onSelect={handleSelectModel} />
            {labelFor(selectedModel) && (
              <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                Answering: {labelFor(selectedModel)}
              </span>
            )}
          </div>
        )}
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-5 py-4 flex flex-col gap-4">
        {noModelAvailable && (
          <div
            className="px-4 py-3 rounded-xl text-sm"
            style={{ background: 'var(--bg-input)', border: '1px solid var(--border)', color: 'var(--text-secondary)' }}
          >
            No models are available right now. Start the local Ollama server
            (<code className="px-1 rounded text-xs" style={{ background: 'var(--bg-muted)' }}>ollama serve</code>)
            and refresh the page.
          </div>
        )}
        {messages.map((msg, i) => (
          <div key={i} className={`flex flex-col gap-2 ${msg.role === 'user' ? 'items-end' : 'items-start'}`}>
            <div
              className="max-w-[85%] px-4 py-2.5 rounded-2xl text-sm leading-relaxed"
              style={{
                background: msg.role === 'user' ? 'var(--green-light)' : 'var(--bg-input)',
                color: msg.role === 'user' ? 'var(--green-text)' : 'var(--text-primary)',
                border: msg.role === 'ai' ? '1px solid var(--border)' : 'none',
                borderRadius: msg.role === 'user' ? '18px 18px 4px 18px' : '18px 18px 18px 4px',
              }}
            >
              {msg.role === 'ai' ? (
                <ReactMarkdown
                  components={{
                    p: ({ children }) => <p className="mb-1 last:mb-0">{children}</p>,
                    strong: ({ children }) => <strong className="font-semibold">{children}</strong>,
                    em: ({ children }) => <em className="italic">{children}</em>,
                    ul: ({ children }) => <ul className="list-disc pl-4 mb-1">{children}</ul>,
                    ol: ({ children }) => <ol className="list-decimal pl-4 mb-1">{children}</ol>,
                    li: ({ children }) => <li className="mb-0.5">{children}</li>,
                    h1: ({ children }) => <h1 className="font-bold text-base mb-1">{children}</h1>,
                    h2: ({ children }) => <h2 className="font-bold mb-1">{children}</h2>,
                    h3: ({ children }) => <h3 className="font-semibold mb-1">{children}</h3>,
                    code: ({ children }) => (
                      <code className="px-1 rounded text-xs" style={{ background: 'var(--bg-muted)' }}>
                        {children}
                      </code>
                    ),
                  }}
                >
                  {msg.content}
                </ReactMarkdown>
              ) : (
                msg.content
              )}
            </div>

            {/* Per-message model attribution — makes "which model answered" clear in the demo */}
            {msg.role === 'ai' && labelFor(msg.model) && (
              <span className="text-[0.65rem] px-1" style={{ color: 'var(--text-muted)' }}>
                via {labelFor(msg.model)}
              </span>
            )}

            {/* Furniture cards */}
            {msg.role === 'ai' && (msg.designResponse?.furniture_recommendations?.length ?? 0) > 0 && (
              <div className="w-full overflow-x-auto pb-1">
                <div className="flex gap-3">
                  {msg.designResponse!.furniture_recommendations.map((item, j) => (
                    <FurnitureCard
                      key={j}
                      item={item}
                      onAdd={() => onAddFurniture(item, msg.designResponse!.image_prompt)}
                      isLoading={isLoading}
                    />
                  ))}
                </div>
              </div>
            )}
          </div>
        ))}

        {isLoading && (
          <div className="flex items-start">
            <div
              className="px-4 py-2.5 rounded-2xl text-sm"
              style={{
                background: 'var(--bg-input)',
                border: '1px solid var(--border)',
                borderRadius: '18px 18px 18px 4px',
                color: 'var(--text-muted)',
              }}
            >
              Thinking…
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="px-4 py-3 border-t flex gap-2 items-end" style={{ borderColor: 'var(--border)' }}>
        <textarea
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          disabled={inputDisabled}
          placeholder={
            noModelAvailable || modelsError
              ? 'Select an available model to start…'
              : 'Describe your room or ask for suggestions…'
          }
          rows={1}
          className="flex-1 resize-none rounded-xl px-4 py-2.5 text-sm outline-none border"
          style={{
            background: 'var(--bg-input)',
            borderColor: 'var(--border-input)',
            color: 'var(--text-primary)',
            maxHeight: 120,
          }}
        />
        <button
          onClick={handleSend}
          disabled={inputDisabled || !input.trim()}
          className="px-4 py-2.5 rounded-xl text-sm font-semibold transition-colors cursor-pointer flex-shrink-0"
          style={{
            background: inputDisabled || !input.trim() ? 'var(--border)' : 'var(--green)',
            color: inputDisabled || !input.trim() ? 'var(--text-muted)' : '#fff',
          }}
        >
          Send
        </button>
      </div>
    </div>
  )
}
