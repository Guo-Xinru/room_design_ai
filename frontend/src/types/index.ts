export interface FurnitureItem {
  name: string
  description: string
  reason: string
}

export interface DesignResponse {
  furniture_recommendations: FurnitureItem[]
  layout_suggestions: string
  image_prompt: string
  response_text: string
  image_result: string | null
  // App-filled transport metadata (see backend schemas.py): the model that
  // answered this turn, and whether picking a new model reset the session.
  model?: string | null
  model_switched?: boolean
}

// One entry from GET /models. `available=false` entries are still returned
// (rendered greyed out, never hidden) and carry a `reason`.
export interface ModelInfo {
  id: string
  label: string
  backend: string
  available: boolean
  reason?: string
}

export interface Message {
  role: 'user' | 'ai'
  content: string
  designResponse?: DesignResponse
  // Model id that produced this ai message (for the per-message label).
  model?: string | null
}

export type StyleOption =
  | 'Scandinavian'
  | 'Modern'
  | 'Industrial'
  | 'Japandi'
  | 'Bohemian'
  | 'Custom'

export type Screen = 'landing' | 'onboard' | 'editor'
