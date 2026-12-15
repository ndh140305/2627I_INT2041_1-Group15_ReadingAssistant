import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'

import * as docs from '../api/documents'
import type { JobStatus } from '../api/documents'
import JobProgress from '../components/JobProgress'

export default function UploadStatus() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [status, setStatus] = useState<JobStatus | null>(null)
  const [error, setError] = useState<string | null>(null)
  const timer = useRef<number | null>(null)

  const poll = useCallback(async () => {
    if (!id) return
    try {
      const result = await docs.getJobStatus(id)
      setStatus(result)
      if (result.status === 'queued' || result.status === 'processing') {
        timer.current = window.setTimeout(poll, 2000)
      }
    } catch (err) {
      setError((err as { detail?: string }).detail || 'Không lấy được tiến trình')
    }
  }, [id])

  useEffect(() => {
    void poll()
    return () => {
      if (timer.current) window.clearTimeout(timer.current)
    }
  }, [poll])

  async function handleRetry() {
    if (!id) return
    try {
      const result = await docs.retryDocument(id)
      setStatus(result)
      timer.current = window.setTimeout(poll, 2000)
    } catch (err) {
      setError((err as { detail?: string }).detail || 'Thử lại thất bại')
    }
  }

  return (
    <main className="page">
      <h1>Tiến trình xử lý</h1>
      {error && <p className="error-text">{error}</p>}
      <JobProgress
        status={status}
        onRetry={handleRetry}
        onOpen={id ? () => navigate(`/documents/${id}/read`) : undefined}
      />
      <Link className="btn" to="/library">
        ← Về thư viện
      </Link>
    </main>
  )
}
