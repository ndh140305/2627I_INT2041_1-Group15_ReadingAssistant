import { apiRequest } from './client'

export type Citation = {
  sentence_id: string | null
  char_start: number
  char_end: number
  quote: string
}

export type Content = {
  id: string
  paragraph_id: string
  type: 'summary' | 'explanation' | 'term' | 'quiz'
  target: string | null
  content: string
  citations: Citation[]
  is_valid: boolean
}

export type Sentence = {
  id: string
  ordinal: number
  text: string
  char_start: number
  char_end: number
}

export type ParagraphDetail = {
  id: string
  ordinal: number
  page_no: number
  bbox: Record<string, number> | null
  text: string
  char_start: number | null
  char_end: number | null
  intrinsic_score: number | null
  intrinsic_level: 'easy' | 'medium' | 'hard' | null
  intrinsic_confidence: string | null
  model_used: string | null
  is_prose: boolean
  sentences: Sentence[]
  contents: Content[]
}

export type Suggestion = {
  id: string
  session_id: string
  paragraph_id: string
  type: string
  content: string
  citation: string | null
  is_valid: boolean
  feedback: string | null
}

export function getParagraph(id: string) {
  return apiRequest<ParagraphDetail>(`/api/paragraphs/${id}`)
}

export function getParagraphContents(id: string) {
  return apiRequest<Content[]>(`/api/paragraphs/${id}/contents`)
}

export function ensureParagraphContents(
  id: string,
  options?: { sessionId?: string; contentType?: 'summary' | 'explanation' | 'term' | 'quiz' },
) {
  const params = new URLSearchParams()
  if (options?.sessionId) params.set('session_id', options.sessionId)
  if (options?.contentType) params.set('content_type', options.contentType)
  const query = params.toString()
  return apiRequest<Content[]>(`/api/paragraphs/${id}/contents${query ? `?${query}` : ''}`, {
    method: 'POST',
  })
}

export function createSuggestion(sessionId: string, paragraphId: string, type: string) {
  return apiRequest<Suggestion>('/api/suggestions', {
    method: 'POST',
    body: { session_id: sessionId, paragraph_id: paragraphId, type },
  })
}

export function sendSuggestionFeedback(id: string, feedback: string) {
  return apiRequest<Suggestion>(`/api/suggestions/${id}/feedback`, {
    method: 'POST',
    body: { feedback },
  })
}
