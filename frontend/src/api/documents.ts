import { apiBlob, apiForm, apiRequest } from './client'

export type DocumentItem = {
  id: string
  title: string
  original_filename: string | null
  num_pages: number | null
  status: 'pending' | 'processing' | 'ready' | 'failed'
  visibility: string
  size_bytes: number | null
  created_at: string
}

export type DocumentList = { items: DocumentItem[]; total: number }

export type UploadResult = { document_id: string; job_id: string | null; deduplicated: boolean }

export type JobStatus = {
  document_id: string
  job_id: string | null
  status: string
  stage: string | null
  progress: number
  error: string | null
  attempts: number
}

export type Paragraph = {
  id: string
  ordinal: number
  page_no: number
  bbox: {
    x0: number
    y0: number
    x1: number
    y1: number
    page_no: number
    page_width?: number | null
    page_height?: number | null
  } | null
  text: string
  char_start: number | null
  char_end: number | null
  intrinsic_score: number | null
  intrinsic_level: 'easy' | 'medium' | 'hard' | null
  intrinsic_confidence: string | null
  model_used: string | null
  is_prose: boolean
}

export type ParagraphList = { items: Paragraph[]; total: number }

export function listDocuments(limit = 50, offset = 0) {
  return apiRequest<DocumentList>(`/api/documents?limit=${limit}&offset=${offset}`)
}

export function getDocument(id: string) {
  return apiRequest<DocumentItem>(`/api/documents/${id}`)
}

export function deleteDocument(id: string) {
  return apiRequest<void>(`/api/documents/${id}`, { method: 'DELETE' })
}

export function uploadDocument(file: File, title?: string) {
  const form = new FormData()
  form.append('file', file)
  if (title) form.append('title', title)
  return apiForm<UploadResult>('/api/documents', form)
}

export function getJobStatus(id: string) {
  return apiRequest<JobStatus>(`/api/documents/${id}/status`)
}

export function retryDocument(id: string) {
  return apiRequest<JobStatus>(`/api/documents/${id}/retry`, { method: 'POST' })
}

export function listParagraphs(id: string, limit = 200) {
  return apiRequest<ParagraphList>(`/api/documents/${id}/paragraphs?limit=${limit}`)
}

export function fetchPdfBlob(id: string) {
  return apiBlob(`/api/documents/${id}/file`)
}
