import { apiRequest } from './client'

export type ReadingSession = {
  id: string
  document_id: string
  document_title: string | null
  session_no: number
  adaptive_enabled: boolean
  initial_threshold: number
  started_at: string
  ended_at: string | null
}

export type Dashboard = {
  session_id: string
  paragraphs_read: number
  quiz_accuracy: number | null
  terms_looked_up: number
  paragraphs_not_mastered: number
  empty: boolean
  total_paragraphs: number
}

export type Quiz = {
  id: string
  session_id: string
  paragraph_id: string
  round_no: number
  question_type: 'fill_blank' | 'true_false' | 'matching' | 'multiple_choice'
  question: string
  options: Record<string, unknown> | null
  source_sentence: string | null
  is_correct: boolean | null
  answer?: unknown
}

export type QuizAnswer = {
  quiz_id: string
  is_correct: boolean
  correct_answer: unknown
  source_sentence: string | null
  next_round: number | null
  done: boolean
}

export function createSession(documentId: string, adaptiveEnabled: boolean) {
  return apiRequest<ReadingSession>('/api/sessions', {
    method: 'POST',
    body: { document_id: documentId, adaptive_enabled: adaptiveEnabled },
  })
}

export function getSession(sessionId: string) {
  return apiRequest<ReadingSession>(`/api/sessions/${sessionId}`)
}

export function listSessions(limit = 20) {
  return apiRequest<ReadingSession[]>(`/api/sessions?limit=${limit}`)
}

export type SessionParagraph = {
  id: string
  ordinal: number
  page_no: number
  intrinsic_level: string | null
  intrinsic_score: number | null
  text_snippet: string
}

export type SessionQuiz = {
  id: string
  paragraph_id: string
  paragraph_ordinal: number
  round_no: number
  question_type: string
  question: string
  source_sentence: string | null
  is_correct: boolean | null
  partial_score: number | null
}

export type SessionTerm = {
  paragraph_id: string
  paragraph_ordinal: number
  content: string
  created_at: string
}

export type SessionDetail = ReadingSession & {
  paragraphs_read: number
  total_paragraphs: number
  quiz_accuracy: number | null
  terms_looked_up: number
  paragraphs_not_mastered: number
  paragraphs: SessionParagraph[]
  quizzes: SessionQuiz[]
  terms: SessionTerm[]
}

export function getSessionDetail(sessionId: string) {
  return apiRequest<SessionDetail>(`/api/sessions/${sessionId}/detail`)
}

export type EventPayload = {
  type: string
  paragraph_id: string | null
  value: Record<string, unknown>
  occurred_at?: string
}

export function postEvents(sessionId: string, events: EventPayload[]) {
  return apiRequest<{ accepted: number }>(`/api/sessions/${sessionId}/events`, {
    method: 'POST',
    body: { events },
  })
}

export function getDashboard(sessionId: string) {
  return apiRequest<Dashboard>(`/api/sessions/${sessionId}/dashboard`)
}

export function listQuizzes(sessionId: string, paragraphId: string) {
  return apiRequest<Quiz[]>(
    `/api/quizzes?session_id=${encodeURIComponent(sessionId)}&paragraph_id=${encodeURIComponent(paragraphId)}`,
  )
}

export function createQuiz(sessionId: string, paragraphId: string, roundNo: number) {
  return apiRequest<Quiz>('/api/quizzes', {
    method: 'POST',
    body: { session_id: sessionId, paragraph_id: paragraphId, round_no: roundNo },
  })
}

export function answerQuiz(quizId: string, answer: unknown) {
  return apiRequest<QuizAnswer>(`/api/quizzes/${quizId}/answer`, {
    method: 'POST',
    body: { answer },
  })
}
