import { useEffect, useState } from 'react'

import * as contentsApi from '../api/contents'
import type { Content } from '../api/contents'
import { once } from '../lib/inflight'

type Props = {
  sessionId: string
  paragraphId: string
  onClose: () => void
  onOpenQuiz?: () => void
  onCitationClick: (quote: string) => void
}

type Step = 'summary' | 'explanation' | 'term'

const STEP_LABEL: Record<Step, string> = {
  summary: 'Tóm tắt đoạn',
  explanation: 'Diễn giải đơn giản hơn',
  term: 'Thuật ngữ quan trọng',
}

/**
 * Two-step reading support (D5): summary -> simpler explanation, plus a term
 * lookup. Each panel loads exactly one content type and asks the backend to
 * materialise it (counting the lookup on the dashboard).
 */
export default function SupportPanel({
  sessionId,
  paragraphId,
  onClose,
  onOpenQuiz,
  onCitationClick,
}: Props) {
  const [step, setStep] = useState<Step>('summary')
  const [content, setContent] = useState<Content | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [suggestionId, setSuggestionId] = useState<string | null>(null)
  const [feedbackGiven, setFeedbackGiven] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    setLoading(true)
    setError(null)
    setContent(null)
    setSuggestionId(null)
    setFeedbackGiven(null)
    ;(async () => {
      try {
        await once(`suggestion:${sessionId}:${paragraphId}:${step}`, () =>
          contentsApi.createSuggestion(sessionId, paragraphId, step),
        ).then((s) => {
          if (active) setSuggestionId(s.id)
        })
        const all = await once(`contents:${paragraphId}:${step}`, () =>
          contentsApi.ensureParagraphContents(paragraphId, { contentType: step }),
        )
        if (!active) return
        const match = all.find((c) => c.type === step) || null
        setContent(match)
      } catch (err) {
        if (active) setError((err as { detail?: string }).detail || 'Không tải được hỗ trợ')
      } finally {
        if (active) setLoading(false)
      }
    })()
    return () => {
      active = false
    }
  }, [sessionId, paragraphId, step])

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [onClose])

  async function feedback(value: 'helpful' | 'not_helpful') {
    if (!suggestionId) return
    try {
      await contentsApi.sendSuggestionFeedback(suggestionId, value)
      setFeedbackGiven(value)
    } catch {
      // non-critical
    }
  }

  return (
    <aside className="support-panel" role="dialog" aria-label="Hỗ trợ đọc">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <strong>{STEP_LABEL[step]}</strong>
        <button className="btn" onClick={onClose}>
          Đóng
        </button>
      </div>

      <div className="stack" style={{ marginTop: 12 }}>
        {loading && <p className="muted">Đang tạo nội dung…</p>}
        {error && <p className="error-text">{error}</p>}
        {!loading && !error && !content && (
          <p className="muted">Chưa có hỗ trợ cho đoạn này (đoạn không phải văn xuôi).</p>
        )}
        {content && !content.is_valid && (
          <p className="error-text">Nội dung này chưa được kiểm chứng (thiếu trích dẫn hợp lệ).</p>
        )}
        {content && (
          <div>
            {content.target && (
              <p>
                <strong>Thuật ngữ:</strong> {content.target}
              </p>
            )}
            <p>{content.content}</p>
            {content.citations.length > 0 && (
              <div className="muted" style={{ fontSize: '0.85rem' }}>
                Nguồn:{' '}
                {content.citations.map((c, i) => (
                  <span
                    key={i}
                    className="citation"
                    role="button"
                    tabIndex={0}
                    onClick={() => onCitationClick(c.quote)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') onCitationClick(c.quote)
                    }}
                  >
                    {c.quote.slice(0, 80)}
                    {c.quote.length > 80 ? '…' : ''}
                  </span>
                ))}
              </div>
            )}
          </div>
        )}

        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {step !== 'summary' && (
            <button className="btn" onClick={() => setStep('summary')}>
              ← Tóm tắt
            </button>
          )}
          {step !== 'explanation' && (
            <button className="btn" onClick={() => setStep('explanation')}>
              Diễn giải đơn giản hơn →
            </button>
          )}
          {step !== 'term' && (
            <button className="btn" onClick={() => setStep('term')}>
              Thuật ngữ
            </button>
          )}
          <button
            className={`btn${feedbackGiven === 'helpful' ? ' primary' : ''}`}
            onClick={() => feedback('helpful')}
          >
            Hữu ích
          </button>
          <button
            className={`btn${feedbackGiven === 'not_helpful' ? ' primary' : ''}`}
            onClick={() => feedback('not_helpful')}
          >
            Chưa rõ
          </button>
        </div>
        {onOpenQuiz && (
          <div style={{ paddingTop: 8, borderTop: '1px solid var(--border)' }}>
            <button className="btn primary" style={{ width: '100%' }} onClick={onOpenQuiz}>
              Làm bài kiểm tra (Quiz) cho đoạn này
            </button>
          </div>
        )}
      </div>
    </aside>
  )
}
