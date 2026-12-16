import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import * as learningApi from '../api/learning'
import type { Dashboard as DashboardType, ReadingSession } from '../api/learning'
import DashboardCards from '../components/DashboardCards'

export default function Dashboard() {
  const [sessions, setSessions] = useState<ReadingSession[]>([])
  const [selected, setSelected] = useState<string | null>(null)
  const [data, setData] = useState<DashboardType | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    ;(async () => {
      try {
        const list = await learningApi.listSessions()
        if (!active) return
        setSessions(list)
        if (list.length > 0) setSelected(list[0].id)
        else setLoading(false)
      } catch (err) {
        if (active) {
          setError((err as { detail?: string }).detail || 'Không tải được phiên')
          setLoading(false)
        }
      }
    })()
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    if (!selected) return
    let active = true
    setLoading(true)
    ;(async () => {
      try {
        const result = await learningApi.getDashboard(selected)
        if (active) setData(result)
      } catch (err) {
        if (active) setError((err as { detail?: string }).detail || 'Không tải được dashboard')
      } finally {
        if (active) setLoading(false)
      }
    })()
    return () => {
      active = false
    }
  }, [selected])

  const selectedSession = sessions.find((s) => s.id === selected) ?? null

  return (
    <main className="page">
      <h1>Dashboard</h1>
      {error && <p className="error-text">{error}</p>}

      {sessions.length > 0 && (
        <div className="card">
          <label htmlFor="session-select">Chọn phiên đọc</label>
          <select
            id="session-select"
            value={selected ?? ''}
            onChange={(e) => setSelected(e.target.value)}
          >
            {sessions.map((s) => (
              <option key={s.id} value={s.id}>
                {s.document_title ?? 'Không rõ tài liệu'} — Phiên {s.session_no} ·{' '}
                {new Date(s.started_at).toLocaleString('vi-VN')} ·{' '}
                {s.adaptive_enabled ? 'Adaptive' : 'Thường'}
              </option>
            ))}
          </select>
        </div>
      )}

      {selectedSession && (
        <div className="card">
          <div className="muted">Tài liệu đang xem thống kê</div>
          <div className="title">{selectedSession.document_title ?? 'Không rõ tài liệu'}</div>
          <div className="muted" style={{ fontSize: '0.85rem' }}>
            Phiên {selectedSession.session_no} ·{' '}
            {new Date(selectedSession.started_at).toLocaleString('vi-VN')} ·{' '}
            {selectedSession.adaptive_enabled ? 'Adaptive' : 'Thường'} · ngưỡng ban đầu{' '}
            {selectedSession.initial_threshold} ·{' '}
            <Link to={`/sessions/${selectedSession.id}`}>Chi tiết phiên</Link> ·{' '}
            <Link to={`/documents/${selectedSession.document_id}/read`}>Mở tài liệu</Link>
          </div>
        </div>
      )}

      {loading && <p className="muted">Đang tải…</p>}

      {!loading && sessions.length === 0 && (
        <div className="card">
          <p className="muted">Chưa có dữ liệu phiên. Hãy đọc một tài liệu để bắt đầu.</p>
          <Link className="btn primary" to="/library">
            Đi tới thư viện
          </Link>
        </div>
      )}

      {data && (
        <>
          {data.empty && (
            <p className="muted">Phiên này chưa có hoạt động nào được ghi nhận.</p>
          )}
          <DashboardCards data={data} />
        </>
      )}
    </main>
  )
}
