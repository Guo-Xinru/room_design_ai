'use client'

import { useState } from 'react'
import { Screen } from '@/types'
import LandingScreen from './LandingScreen'
import OnboardScreen from './OnboardScreen'
import EditorScreen from './editor/EditorScreen'

export default function AppShell() {
  const [screen, setScreen] = useState<Screen>('landing')
  const [roomImage, setRoomImage] = useState<File | null>(null)
  const [initialQuery, setInitialQuery] = useState('')

  if (screen === 'landing') {
    return <LandingScreen onStart={() => setScreen('onboard')} />
  }

  if (screen === 'onboard') {
    return (
      <OnboardScreen
        onBack={() => setScreen('landing')}
        onContinue={(image, query) => {
          setRoomImage(image)
          setInitialQuery(query)
          setScreen('editor')
        }}
      />
    )
  }

  return <EditorScreen roomImage={roomImage} initialQuery={initialQuery} />
}
