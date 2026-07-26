'use client'

import { useEffect, useRef } from 'react'
import { FurnitureItem, StyleOption } from '@/types'
import { useChat, STYLE_PROMPTS } from '@/hooks/useChat'
import { useModels } from '@/hooks/useModels'
import ImagePanel from './ImagePanel'
import ChatPanel from './ChatPanel'

interface Props {
  roomImage: File | null
  selectedStyle: StyleOption
  customStyleText: string
}

export default function EditorScreen({ roomImage, selectedStyle, customStyleText }: Props) {
  const { models, loading: modelsLoading, error: modelsError } = useModels()
  const { messages, isLoading, model, selectModel, sendMessage, addLocalMessage } = useChat()
  const initialSent = useRef(false)

  // Default to the first available model once the list arrives. Nothing is
  // selectable until then, so no conversation can start against a phantom model.
  useEffect(() => {
    if (model || models.length === 0) return
    const firstAvailable = models.find(m => m.available)
    if (firstAvailable) selectModel(firstAvailable.id)
  }, [models, model, selectModel])

  // Send the opening style prompt only once a model is actually selected, so
  // the first turn is routed to a real backend rather than the default null.
  useEffect(() => {
    if (initialSent.current || !model) return
    initialSent.current = true
    const prompt = selectedStyle === 'Custom' ? customStyleText : STYLE_PROMPTS[selectedStyle]
    if (prompt) sendMessage(prompt)
  }, [model]) // eslint-disable-line react-hooks/exhaustive-deps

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
          models={models}
          selectedModel={model}
          modelsLoading={modelsLoading}
          modelsError={modelsError}
          hasMessages={messages.length > 0}
          onSelectModel={selectModel}
          onSend={text => sendMessage(text)}
          onAddFurniture={handleAddFurniture}
        />
      </div>
    </div>
  )
}
