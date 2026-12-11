import { apiFetch } from './client'

export type DocumentItem = {
  id: string
  title: string
  original_filename: string | null
  num_pages: number | null
  size_bytes: number | null
  visibility: string
  status: string
  sha256: string | null
  created_at: string
}

export type DocumentList = { items: DocumentItem[]; total: number }
export type UploadOut = { document_id: string; job_id: string }
export type JobStatus = {
  id: string
  status: string
  stage: string | null
  progress: number
  error: string | null
  attempts: number
}

export function listDocuments(limit = 20, offset = 0) {
  return apiFetch<DocumentList>(`/api/documents?limit=${limit}&offset=${offset}`)
}

export function uploadDocument(file: File, title?: string) {
  const form = new FormData()
  form.append('file', file)
  if (title) form.append('title', title)
  return apiFetch<UploadOut>('/api/documents', { method: 'POST', body: form })
}

export function getDocumentStatus(documentId: string) {
  return apiFetch<JobStatus>(`/api/documents/${documentId}/status`)
}
