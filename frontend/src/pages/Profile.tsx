import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import * as authApi from '../api/auth'
import type { Profile as ProfileType } from '../api/auth'
import * as learningApi from '../api/learning'
import type { ReadingSession } from '../api/learning'
import { useAuth } from '../auth/context'

export default function Profile() {
  const { user } = useAuth()
  const [profile, setProfile] = useState<ProfileType | null>(null)
  const [displayName, setDisplayName] = useState('')
  const [threshold, setThreshold] = useState(4)
  const [wpm, setWpm] = useState(230)
  const [sessions, setSessions] = useState<ReadingSession[]>([])
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    ;(async () => {
      try {
        const [p, list] = await Promise.all([authApi.getProfile(), learningApi.listSessions()])
        if (!active) return
        setProfile(p)
        setDisplayName(p.display_name || '')
        setThreshold(p.threshold)
        setWpm(Math.round(p.reading_speed_wpm))
        setSessions(list)
      } catch (err) {
        if (active) setError((err as { detail?: string }).detail || 'Không tải được hồ sơ')
      }
    })()
    return () => {
      active = false
    }
  }, [])

  async function save(event: React.FormEvent) {
    event.preventDefault()
    setMessage(null)
    setError(null)
    try {
      const updated = await authApi.updateProfile({
        display_name: displayName || null,
        threshold,
        reading_speed_wpm: wpm,
      })
      setProfile(updated)
      setMessage('Đã lưu hồ sơ')
    } catch (err) {
      setError((err as { detail?: string }).detail || 'Lưu thất bại')
    }
  }

  return (
    <main className="page">
      <h1>Hồ sơ</h1>
      {error && <p className="error-text">{error}</p>}
      {message && <p style={{ color: '#1b5e34' }}>{message}</p>}

      <form className="card stack" onSubmit={save}>
        <div>
          <label htmlFor="email">Email</label>
          <input id="email" value={profile?.email || user?.email || ''} disabled />
        </div>
        <div>
          <label htmlFor="display">Tên hiển thị</label>
          <input id="display" value={displayName} onChange={(e) => setDisplayName(e.target.value)} />
        </div>
        <div>
          <label htmlFor="threshold">Ngưỡng thích ứng ({threshold}) — 3 đến 8</label>
          <input
            id="threshold"
            type="range"
            min={3}
            max={8}
            value={threshold}
            onChange={(e) => setThreshold(Number(e.target.value))}
          />
        </div>
        <div>
          <label htmlFor="wpm">Tốc độ đọc (wpm)</label>
          <input
            id="wpm"
            type="number"
            min={50}
            max={600}
            value={wpm}
            onChange={(e) => setWpm(Number(e.target.value))}
          />
        </div>
        <div>
          <label>Vai trò</label>
          <input value={profile?.role || user?.role || ''} disabled />
        </div>
        <button className="btn primary" type="submit">
          Lưu
        </button>
      </form>

      <div className="card">
        <h2>Lịch sử phiên</h2>
        {sessions.length === 0 && <p className="muted">Chưa có phiên nào.</p>}
        {sessions.map((s) => (
          <Link
            className="list-row"
            key={s.id}
            to={`/sessions/${s.id}`}
            style={{ textDecoration: 'none', color: 'inherit' }}
          >
            <div className="grow">
              <div className="title">
                Phiên {s.session_no} · {s.document_title ?? 'Không rõ tài liệu'}
              </div>
              <div className="muted" style={{ fontSize: '0.85rem' }}>
                {new Date(s.started_at).toLocaleString('vi-VN')}
              </div>
            </div>
            <span className="badge">{s.adaptive_enabled ? 'Adaptive' : 'Thường'}</span>
            <span className="btn">Chi tiết →</span>
          </Link>
        ))}
      </div>
    </main>
  )
}
