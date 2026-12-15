import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { useAuth } from '../auth/context'

export default function Register() {
  const { register } = useAuth()
  const navigate = useNavigate()
  const [displayName, setDisplayName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault()
    setError(null)
    if (password.length < 8) {
      setError('Mật khẩu phải có ít nhất 8 ký tự')
      return
    }
    setSubmitting(true)
    try {
      await register(email, password, displayName || undefined)
      navigate('/library')
    } catch (err) {
      setError((err as { detail?: string }).detail || 'Đăng ký thất bại')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="auth-page">
      <div className="auth-side">
        <div className="brand">
          <span className="brand-mark">L</span> Lectio
        </div>
        <div className="auth-pitch">
          <h1>Bắt đầu xây dựng thư viện đọc của bạn.</h1>
          <p>
            Mỗi tài liệu bạn tải lên được chấm độ khó, tô màu theo mức, và hỗ trợ ngay khi bạn gặp đoạn
            khó — kèm trích dẫn để bạn kiểm chứng.
          </p>
          <div className="auth-sample">
            <div className="meta">
              <span>Đoạn 3 · Trang 1</span>
              <span className="badge medium">Vừa · 0.54</span>
            </div>
            <p>
              Scaled dot-product attention compares a query with a set of keys, producing alignment scores
              that are normalised before they are applied.
            </p>
          </div>
        </div>
        <div className="auth-foot">Nhóm 15 · Tương tác người – máy · INT2041</div>
      </div>

      <div className="auth-main">
        <div className="auth-card">
          <div className="brand">
            <span className="brand-mark">L</span> Lectio
          </div>
          {error && <div className="auth-alert">{error}</div>}
          <h1>Tạo tài khoản</h1>
          <p className="sub">Bắt đầu xây dựng thư viện đọc của bạn.</p>
          <form onSubmit={onSubmit}>
            <div className="field">
              <label htmlFor="display">
                Tên hiển thị <span className="muted" style={{ fontWeight: 400 }}>(tuỳ chọn)</span>
              </label>
              <input
                id="display"
                autoComplete="name"
                placeholder="Nguyễn Văn A"
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="email">Email</label>
              <input
                id="email"
                type="email"
                required
                autoComplete="email"
                placeholder="ban@university.edu.vn"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="password">Mật khẩu</label>
              <input
                id="password"
                type="password"
                required
                minLength={8}
                autoComplete="new-password"
                placeholder="Tối thiểu 8 ký tự"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
            <button className="btn primary" type="submit" disabled={submitting}>
              {submitting ? 'Đang tạo tài khoản…' : 'Tạo tài khoản'}
            </button>
          </form>
          <div className="auth-alt">
            Đã có tài khoản? <Link to="/login">Đăng nhập</Link>
          </div>
        </div>
      </div>
    </main>
  )
}
