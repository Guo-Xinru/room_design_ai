export interface FurnitureItem {
  name: string
  category: string
  price: number
  short_description: string
  link?: string
  depth?: number
  height?: number
  width?: number
  relevance_score?: number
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
