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
}

export interface Message {
  role: 'user' | 'ai'
  content: string
  designResponse?: DesignResponse
}

export type StyleOption =
  | 'Scandinavian'
  | 'Modern'
  | 'Industrial'
  | 'Japandi'
  | 'Bohemian'
  | 'Custom'

export type Screen = 'landing' | 'onboard' | 'editor'
