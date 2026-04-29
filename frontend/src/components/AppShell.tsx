'use client'

import { useState } from 'react'
import { Screen, StyleOption } from '@/types'
import LandingScreen from './LandingScreen'
import OnboardScreen from './OnboardScreen'
import EditorScreen from './editor/EditorScreen'

export default function AppShell() {
  const [screen, setScreen] = useState<Screen>('landing')
  const [roomImage, setRoomImage] = useState<File | null>(null)
  const [selectedStyle, setSelectedStyle] = useState<StyleOption | null>(null)
  const [customStyleText, setCustomStyleText] = useState('')

  if (screen === 'landing') {
    return <LandingScreen onStart={() => setScreen('onboard')} />
  }

  if (screen === 'onboard') {
    return (
      <OnboardScreen
        onBack={() => setScreen('landing')}
        onContinue={(image, style, custom) => {
          setRoomImage(image)
          setSelectedStyle(style)
          setCustomStyleText(custom)
          setScreen('editor')
        }}
      />
    )
  }

  return (
    <EditorScreen
      roomImage={roomImage}
      selectedStyle={selectedStyle!}
      customStyleText={customStyleText}
    />
  )
}
