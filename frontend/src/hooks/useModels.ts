'use client'

import { useEffect, useState } from 'react'
import axios from 'axios'
import { ModelInfo } from '@/types'

const API = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000'

/**
 * Fetches the selectable conversation models from the backend once on mount.
 * The list is the single source of truth for the selector — the frontend
 * hardcodes no model names. `error` is set when the API itself is unreachable
 * (distinct from a model being merely unavailable, which is a flag on an item).
 */
export function useModels() {
  const [models, setModels] = useState<ModelInfo[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(false)

  useEffect(() => {
    let cancelled = false
    axios
      .get<{ models: ModelInfo[] }>(`${API}/models`)
      .then(({ data }) => {
        if (!cancelled) setModels(data.models ?? [])
      })
      .catch(() => {
        if (!cancelled) setError(true)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  return { models, loading, error }
}
