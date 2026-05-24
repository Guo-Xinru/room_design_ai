'use client'

import { useEffect, useRef } from 'react'
import { FurnitureItem, StyleOption } from '@/types'
import { useChat, STYLE_PROMPTS } from '@/hooks/useChat'
import ImagePanel from './ImagePanel'
import ChatPanel from './ChatPanel'

interface Props {
  roomImage: File | null
  selectedStyle: StyleOption
  customStyleText: string
}

export default function EditorScreen({ roomImage, selectedStyle, customStyleText }: Props) {
  const { messages, isLoading, sendMessage, addLocalMessage } = useChat()
  const initialSent = useRef(false)

  useEffect(() => {
    if (initialSent.current) return
    initialSent.current = true
    const prompt = selectedStyle === 'Custom'
      ? customStyleText
      : STYLE_PROMPTS[selectedStyle]
    if (prompt) sendMessage(prompt)
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  function handleAddFurniture(item: FurnitureItem, imagePrompt: string) {
    const msg =
      `**Image Generation Prompt for "${item.name}":**\n\n${imagePrompt}`
    addLocalMessage(msg)
  }

  return (
    <div className="h-screen flex overflow-hidden">
      <div style={{ flex: '0 0 58%' }}>
        <ImagePanel roomImage={roomImage} />
      </div>
      <div style={{ flex: '0 0 42%' }}>
        <ChatPanel
          messages={messages}
          isLoading={isLoading}
          onSend={text => sendMessage(text)}
          onAddFurniture={handleAddFurniture}
        />
      </div>
    </div>
  )
}
