'use client'

import { useEffect, useRef } from 'react'
import { StyleOption } from '@/types'
import { useChat, STYLE_PROMPTS } from '@/hooks/useChat'
import ImagePanel from './ImagePanel'
import ChatPanel from './ChatPanel'

interface Props {
  roomImage: File | null
  selectedStyle: StyleOption
  customStyleText: string
}

export default function EditorScreen({ roomImage, selectedStyle, customStyleText }: Props) {
  const { messages, isLoading, imageHistory, sendMessage } = useChat()
  const initialSent = useRef(false)

  // Auto-send initial style message
  useEffect(() => {
    if (initialSent.current) return
    initialSent.current = true
    const prompt = selectedStyle === 'Custom'
      ? customStyleText
      : STYLE_PROMPTS[selectedStyle]
    if (prompt) sendMessage(prompt)
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const latestImageResult = messages
    .filter(m => m.role === 'ai' && m.designResponse?.image_result)
    .at(-1)?.designResponse?.image_result ?? null

  function handleGenerateImage() {
    const lastUserMsg = messages.filter(m => m.role === 'user').at(-1)?.content
    if (lastUserMsg) sendMessage(lastUserMsg, true)
  }

  return (
    <div className="h-screen flex overflow-hidden">
      {/* Left: Image Panel — 58% */}
      <div style={{ flex: '0 0 58%' }}>
        <ImagePanel
          roomImage={roomImage}
          imageResult={latestImageResult}
          imageHistory={imageHistory}
          isLoading={isLoading}
          onGenerateImage={handleGenerateImage}
        />
      </div>

      {/* Right: Chat Panel — 42% */}
      <div style={{ flex: '0 0 42%' }}>
        <ChatPanel
          messages={messages}
          isLoading={isLoading}
          onSend={text => sendMessage(text)}
        />
      </div>
    </div>
  )
}
