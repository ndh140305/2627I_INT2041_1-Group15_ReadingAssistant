import { useQuery } from '@tanstack/react-query'
import { useNavigate, useParams } from 'react-router-dom'
import JobProgress from '../components/JobProgress'
import { getDocumentStatus } from '../api/documents'

export default function UploadStatus() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const status = useQuery({
    queryKey: ['document-status', id],
    queryFn: () => getDocumentStatus(id || ''),
    enabled: Boolean(id),
    refetchInterval: (query) => {
      const value = query.state.data
      return value && (value.status === 'queued' || value.status === 'processing') ? 2000 : false
    },
  })
  if (status.isLoading) return <p>Đang tải trạng thái…</p>
  if (status.isError) return <div className="error-box">{status.error.message}</div>
  if (!status.data) return null
  return (
    <section className="card">
      <h1>Tiến trình xử lý</h1>
      <JobProgress job={status.data} />
      {status.data.status === 'ready' && (
        <button type="button" onClick={() => navigate(`/documents/${id}/read`)}>Mở tài liệu</button>
      )}
    </section>
  )
}
