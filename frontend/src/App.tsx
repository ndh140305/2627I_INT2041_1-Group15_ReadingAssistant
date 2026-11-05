import { useEffect, useState } from 'react'

type Health = { status: string }

export default function App() {
  const [status, setStatus] = useState('đang kiểm tra...')

  useEffect(() => {
    fetch('/api/health')
      .then((response) => response.json())
      .then((data: Health) => setStatus(data.status))
      .catch(() => setStatus('backend chưa chạy'))
  }, [])

  return (
    <main className="app">
      <h1>Trợ lý đọc hiểu tài liệu học thuật</h1>
      <p className="subtitle">Nhóm 15 — Tương tác người – máy</p>
      <p className="status">
        Backend: <strong>{status}</strong>
      </p>
    </main>
  )
}
