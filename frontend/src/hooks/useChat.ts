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
  const [sessionId] = useState(() => crypto.randomUUID())
  const [imageHistory, setImageHistory] = useState<string[]>([])

  async function sendMessage(text: string, generateImage = false) {
    const userMsg: Message = { role: 'user', content: text }
    setMessages(prev => [...prev, userMsg])
    setIsLoading(true)

    try {
      const { data } = await axios.post<DesignResponse>(`${API}/chat`, {
        message: text,
        session_id: sessionId,
        generate_image: generateImage,
      })

      const aiMsg: Message = {
        role: 'ai',
        content: data.response_text,
        designResponse: data,
      }
      setMessages(prev => [...prev, aiMsg])

      if (data.image_result) {
        setImageHistory(prev => [...prev, data.image_result!])
      }

      return data
    } catch (err) {
      const errMsg: Message = {
        role: 'ai',
        content: 'Something went wrong. Please try again.',
      }
      setMessages(prev => [...prev, errMsg])
    } finally {
      setIsLoading(false)
    }
  }

  async function clearSession() {
    await axios.delete(`${API}/chat/${sessionId}`)
    setMessages([])
    setImageHistory([])
  }

  return { messages, isLoading, sessionId, imageHistory, sendMessage, clearSession }
}
