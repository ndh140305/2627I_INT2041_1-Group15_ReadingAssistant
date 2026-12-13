import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import * as docs from '../api/documents'
import type { DocumentItem } from '../api/documents'
import UploadDropzone from '../components/UploadDropzone'

const STATUS_LABEL: Record<string, string> = {
  pending: 'Đang chờ',
  processing: 'Đang xử lý',
  ready: 'Sẵn sàng',
  failed: 'Lỗi',
}

export default function Library() {
  const navigate = useNavigate()
  const [items, setItems] = useState<DocumentItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState<string | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const result = await docs.listDocuments()
      setItems(result.items)
    } catch (err) {
      setError((err as { detail?: string }).detail || 'Không tải được thư viện')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  async function handleUpload(file: File, title?: string) {
    setUploading(true)
    setUploadError(null)
    try {
      const result = await docs.uploadDocument(file, title)
      if (result.deduplicated) {
        navigate(`/documents/${result.document_id}/read`)
      } else {
        navigate(`/documents/${result.document_id}/status`)
      }
    } catch (err) {
      setUploadError((err as { detail?: string }).detail || 'Tải lên thất bại')
    } finally {
      setUploading(false)
    }
  }

  async function handleDelete(item: DocumentItem) {
    if (!window.confirm(`Xoá tài liệu "${item.title}"? Hành động không thể hoàn tác.`)) return
    try {
      await docs.deleteDocument(item.id)
      await load()
    } catch (err) {
      setError((err as { detail?: string }).detail || 'Xoá thất bại')
    }
  }

  return (
    <main className="page">
      <h1>Thư viện của tôi</h1>
      <UploadDropzone onUpload={handleUpload} busy={uploading} error={uploadError} />

      <div className="card">
        {loading && <p className="muted">Đang tải…</p>}
        {error && <p className="error-text">{error}</p>}
        {!loading && items.length === 0 && (
          <p className="muted">Chưa có tài liệu nào. Hãy tải lên PDF đầu tiên của bạn.</p>
        )}
        {items.map((item) => (
          <div className="list-row" key={item.id}>
            <div className="grow">
              <div className="title">{item.title}</div>
              <div className="muted" style={{ fontSize: '0.85rem' }}>
                {item.original_filename} · {item.num_pages ?? '?'} trang
              </div>
            </div>
            <span className={`badge ${item.status}`}>{STATUS_LABEL[item.status] || item.status}</span>
            {item.status === 'ready' ? (
              <Link className="btn primary" to={`/documents/${item.id}/read`}>
                Đọc
              </Link>
            ) : (
              <Link className="btn" to={`/documents/${item.id}/status`}>
                Tiến trình
              </Link>
            )}
            <button className="btn danger" onClick={() => handleDelete(item)}>
              Xoá
            </button>
          </div>
        ))}
      </div>
    </main>
  )
}
