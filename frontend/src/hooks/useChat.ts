'use client'

import { useState } from 'react'
import axios from 'axios'
import { DesignResponse, Message, StyleOption } from '@/types'

const API = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000'

export const STYLE_PROMPTS: Record<StyleOption, string> = {
  Scandinavian: 'I want a Scandinavian style redesign. Clean lines, natural materials, neutral colors with wood accents.',
  Modern: 'I want a modern style redesign. Minimalist, sleek surfaces, monochrome palette with bold accents.',
  Industrial: 'I want an industrial style redesign. Exposed materials, metal accents, raw textures.',
  Japandi: 'I want a Japandi style redesign. Japanese minimalism meets Scandinavian warmth, natural materials.',
  Bohemian: 'I want a Bohemian style redesign. Eclectic, colorful, layered textures and plants.',
  Custom: '',
}

export function useChat() {
  const [messages, setMessages] = useState<Message[]>([])
  const [isLoading, setIsLoading] = useState(false)
  const [sessionId, setSessionId] = useState(() => crypto.randomUUID())
  const [model, setModel] = useState<string | null>(null)

  // Switching models starts a NEW conversation: a fresh session id and cleared
  // history. Anthropic and Ollama use different message-line wire formats, so
  // carrying history across a switch would send an invalid history to the new
  // backend — the reset is deliberate (the backend enforces the same rule as a
  // safety net via model_switched). No-op when the id is unchanged.
  function selectModel(id: string) {
    if (id === model) return
    setSessionId(crypto.randomUUID())
    setMessages([])
    setModel(id)
  }

  async function sendMessage(text: string) {
    const userMsg: Message = { role: 'user', content: text }
    setMessages(prev => [...prev, userMsg])
    setIsLoading(true)

    try {
      const { data } = await axios.post<DesignResponse>(`${API}/chat`, {
        message: text,
        session_id: sessionId,
        model,
      })

      const aiMsg: Message = {
        role: 'ai',
        content: data.response_text,
        designResponse: data,
        model: data.model ?? model,
      }
      setMessages(prev => [...prev, aiMsg])
      return data
    } catch (err) {
      // Surface the backend's business-error detail (409 unavailable model,
      // 503 backend unreachable) verbatim so the user sees a real reason
      // instead of a generic failure.
      let content = 'Something went wrong. Please try again.'
      if (axios.isAxiosError(err)) {
        const detail = err.response?.data?.detail
        if (typeof detail === 'string') content = detail
      }
      setMessages(prev => [...prev, { role: 'ai', content }])
    } finally {
      setIsLoading(false)
    }
  }

  async function clearSession() {
    await axios.delete(`${API}/chat/${sessionId}`)
    setMessages([])
  }

  function addLocalMessage(content: string) {
    const msg: Message = { role: 'ai', content }
    setMessages(prev => [...prev, msg])
  }

  return { messages, isLoading, sessionId, model, selectModel, sendMessage, addLocalMessage, clearSession }
}
