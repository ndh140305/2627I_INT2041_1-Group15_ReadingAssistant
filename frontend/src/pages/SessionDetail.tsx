import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import * as learningApi from '../api/learning'
import type { SessionDetail as SessionDetailType } from '../api/learning'
import DashboardCards from '../components/DashboardCards'

const LEVEL_LABEL: Record<string, string> = { easy: 'Dễ', medium: 'Vừa', hard: 'Khó' }
const QUIZ_TYPE_LABEL: Record<string, string> = {
  fill_blank: 'Điền khuyết',
  true_false: 'Đúng/Sai',
  matching: 'Nối cặp',
  multiple_choice: 'Trắc nghiệm',
}

export default function SessionDetail() {
  const { id } = useParams<{ id: string }>()
  const [data, setData] = useState<SessionDetailType | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!id) return
    let active = true
    setLoading(true)
    ;(async () => {
      try {
        const result = await learningApi.getSessionDetail(id)
        if (active) setData(result)
      } catch (err) {
        if (active) {
          setError((err as { detail?: string }).detail || 'Không tải được chi tiết phiên')
        }
      } finally {
        if (active) setLoading(false)
      }
    })()
    return () => {
      active = false
    }
  }, [id])

  if (loading) return <main className="page muted">Đang tải…</main>
  if (error || !data) {
    return (
      <main className="page">
        <p className="error-text">{error ?? 'Không tìm thấy phiên'}</p>
        <Link className="btn" to="/profile">
          ← Lịch sử phiên
        </Link>
      </main>
    )
  }

  const started = new Date(data.started_at).toLocaleString('vi-VN')

  return (
    <main className="page">
      <p>
        <Link className="btn" to="/profile">
          ← Lịch sử phiên
        </Link>
      </p>
      <h1>{data.document_title ?? 'Không rõ tài liệu'}</h1>

      <div className="card">
        <div className="title">Phiên {data.session_no}</div>
        <div className="muted" style={{ fontSize: '0.9rem' }}>
          Bắt đầu: {started} · {data.adaptive_enabled ? 'Adaptive' : 'Thường'} · ngưỡng ban đầu{' '}
          {data.initial_threshold}
          {data.ended_at ? ` · kết thúc: ${new Date(data.ended_at).toLocaleString('vi-VN')}` : ''}
        </div>
        <div style={{ display: 'flex', gap: 8, marginTop: 10, flexWrap: 'wrap' }}>
          <Link className="btn primary" to={`/documents/${data.document_id}/read`}>
            Mở tài liệu
          </Link>
          <Link className="btn" to="/dashboard">
            Dashboard
          </Link>
        </div>
      </div>

      <DashboardCards
        data={{
          session_id: data.id,
          paragraphs_read: data.paragraphs_read,
          quiz_accuracy: data.quiz_accuracy,
          terms_looked_up: data.terms_looked_up,
          paragraphs_not_mastered: data.paragraphs_not_mastered,
          empty: false,
          total_paragraphs: data.total_paragraphs,
        }}
      />

      <div className="card">
        <h2>Đoạn đã đọc ({data.paragraphs.length})</h2>
        {data.paragraphs.length === 0 && (
          <p className="muted">Phiên này chưa ghi nhận đoạn nào được đọc.</p>
        )}
        {data.paragraphs.map((p) => (
          <div className="list-row" key={p.id}>
            <div className="grow">
              <div className="title">
                Đoạn {p.ordinal + 1} · trang {p.page_no}{' '}
                {p.intrinsic_level && (
                  <span className={`badge ${p.intrinsic_level}`}>
                    {LEVEL_LABEL[p.intrinsic_level] ?? p.intrinsic_level}
                    {p.intrinsic_score != null && ` · ${p.intrinsic_score.toFixed(2)}`}
                  </span>
                )}
              </div>
              <div className="muted" style={{ fontSize: '0.85rem' }}>
                {p.text_snippet}
                {p.text_snippet.length >= 200 ? '…' : ''}
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="card">
        <h2>Quiz đã làm ({data.quizzes.length})</h2>
        {data.quizzes.length === 0 && <p className="muted">Phiên này chưa có quiz nào.</p>}
        {data.quizzes.map((q) => {
          const status =
            q.is_correct == null
              ? 'Chưa làm'
              : q.is_correct
                ? 'Đúng'
                : q.partial_score
                  ? `Đúng một phần (${Math.round(q.partial_score * 100)}%)`
                  : 'Sai'
          return (
            <div className="list-row" key={q.id}>
              <div className="grow">
                <div className="title">
                  Đoạn {q.paragraph_ordinal + 1} · Vòng {q.round_no} ·{' '}
                  {QUIZ_TYPE_LABEL[q.question_type] ?? q.question_type} ·{' '}
                  <span
                    className={q.is_correct ? 'badge' : q.is_correct === false ? 'badge hard' : 'badge'}
                  >
                    {status}
                  </span>
                </div>
                <div className="muted" style={{ fontSize: '0.85rem' }}>
                  {q.question}
                </div>
              </div>
            </div>
          )
        })}
      </div>

      <div className="card">
        <h2>Thuật ngữ đã tra ({data.terms.length})</h2>
        {data.terms.length === 0 && <p className="muted">Phiên này chưa tra thuật ngữ nào.</p>}
        {data.terms.map((t, index) => (
          <div className="list-row" key={`${t.paragraph_id}-${index}`}>
            <div className="grow">
              <div className="title">Đoạn {t.paragraph_ordinal + 1}</div>
              <div className="muted" style={{ fontSize: '0.85rem' }}>
                {t.content}
              </div>
            </div>
          </div>
        ))}
      </div>
    </main>
  )
}
