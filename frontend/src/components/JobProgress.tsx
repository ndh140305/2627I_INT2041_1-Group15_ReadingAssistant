import type { JobStatus } from '../api/documents'

type Props = {
  status: JobStatus | null
  onRetry?: () => void
  onOpen?: () => void
}

const STAGE_LABELS: Record<string, string> = {
  extract: 'Trích văn bản',
  segment: 'Tách đoạn/câu',
  difficulty: 'Chấm độ khó',
  generate: 'Sinh nội dung',
  ready: 'Hoàn tất',
}

// Same words as the library list; the raw API value ("ready") was shown before.
const STATUS_LABELS: Record<string, string> = {
  queued: 'Đang chờ',
  pending: 'Đang chờ',
  processing: 'Đang xử lý',
  ready: 'Sẵn sàng',
  failed: 'Lỗi',
  cancelled: 'Đã huỷ',
}

export default function JobProgress({ status, onRetry, onOpen }: Props) {
  if (!status) return <p className="muted">Đang tải…</p>

  const running = status.status === 'queued' || status.status === 'processing'
  return (
    <div className="card stack">
      <div style={{ display: 'flex', justifyContent: 'space-between' }}>
        <strong>
          {status.status === 'ready'
            ? 'Xử lý xong'
            : status.status === 'failed'
              ? 'Xử lý thất bại'
              : `Đang xử lý — ${STAGE_LABELS[status.stage || ''] || status.stage || ''}`}
        </strong>
        <span className={`badge ${status.status}`}>
          {STATUS_LABELS[status.status] ?? status.status}
        </span>
      </div>
      <div className="progress">
        <span style={{ width: `${Math.min(100, Math.max(0, status.progress))}%` }} />
      </div>
      <p className="muted">{status.progress}%</p>
      {status.error && <p className="error-text">{status.error}</p>}
      {status.status === 'failed' && onRetry && (
        <button className="btn" onClick={onRetry}>
          Thử lại
        </button>
      )}
      {status.status === 'ready' && onOpen && (
        <button className="btn primary" onClick={onOpen}>
          Mở tài liệu
        </button>
      )}
      {running && <p className="muted">Đang tự động cập nhật mỗi 2 giây…</p>}
    </div>
  )
}
