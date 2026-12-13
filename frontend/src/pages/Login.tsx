import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { useAuth } from '../auth/context'

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      await login(email, password)
      navigate('/library')
    } catch (err) {
      setError((err as { detail?: string }).detail || 'Đăng nhập thất bại')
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
          <h1>Đọc tài liệu tiếng Anh, không bị bỏ lại phía sau.</h1>
          <p>
            Tải PDF của bạn lên. Lectio phát hiện đoạn khó bằng tín hiệu hành vi, gợi ý tóm tắt &amp; diễn
            giải có trích dẫn, rồi kiểm tra mức hiểu bằng quiz hai vòng.
          </p>
          <div className="auth-sample">
            <div className="meta">
              <span>Đoạn 4 · Trang 2</span>
              <span className="badge hard">Khó · 0.82</span>
            </div>
            <p>
              The success of the pre-trained representation depends on the{' '}
              <mark>inductive bias</mark> introduced by self-supervision, which may not transfer across
              domains.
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
          <h1>Đăng nhập</h1>
          <p className="sub">Chào mừng trở lại — tiếp tục phiên đọc của bạn.</p>
          <form onSubmit={onSubmit}>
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
                autoComplete="current-password"
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
            <button className="btn primary" type="submit" disabled={submitting}>
              {submitting ? 'Đang đăng nhập…' : 'Đăng nhập'}
            </button>
          </form>
          <div className="auth-alt">
            Chưa có tài khoản? <Link to="/register">Tạo tài khoản</Link>
          </div>
        </div>
      </div>
    </main>
  )
}
