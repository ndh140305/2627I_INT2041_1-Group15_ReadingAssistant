import { useEffect, useState } from 'react'

import * as learningApi from '../api/learning'
import type { Quiz, QuizAnswer } from '../api/learning'
import { once } from '../lib/inflight'

type Props = {
  sessionId: string
  paragraphId: string
  onClose: () => void
}

export default function QuizPanel({ sessionId, paragraphId, onClose }: Props) {
  const [quiz, setQuiz] = useState<Quiz | null>(null)
  const [answer, setAnswer] = useState<string>('')
  const [matching, setMatching] = useState<Record<string, string>>({})
  const [result, setResult] = useState<QuizAnswer | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  async function loadRound(roundNo: number) {
    setLoading(true)
    setError(null)
    setResult(null)
    setAnswer('')
    setMatching({})
    try {
      const created = await once(`quiz:${sessionId}:${paragraphId}:${roundNo}`, () =>
        learningApi.createQuiz(sessionId, paragraphId, roundNo),
      )
      setQuiz(created)
    } catch (err) {
      setError((err as { detail?: string }).detail || 'Không tạo được câu hỏi')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadRound(1)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionId, paragraphId])

  async function submit() {
    if (!quiz) return
    let payload: unknown = answer
    if (quiz.question_type === 'matching') payload = matching
    if (quiz.question_type === 'true_false') payload = answer === 'true'
    try {
      const res = await learningApi.answerQuiz(quiz.id, payload)
      setResult(res)
    } catch (err) {
      setError((err as { detail?: string }).detail || 'Nộp đáp án thất bại')
    }
  }

  return (
    <aside className="support-panel" role="dialog" aria-label="Câu hỏi kiểm tra">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <strong>Kiểm tra hiểu bài — vòng {quiz?.round_no ?? 1}</strong>
        <button className="btn" onClick={onClose}>
          Đóng
        </button>
      </div>

      <div className="stack" style={{ marginTop: 12 }}>
        {loading && <p className="muted">Đang tạo câu hỏi…</p>}
        {error && <p className="error-text">{error}</p>}
        {quiz && (
          <>
            <p>{quiz.question}</p>

            {quiz.question_type === 'fill_blank' && (
              <input
                value={answer}
                onChange={(e) => setAnswer(e.target.value)}
                onKeyDown={(e) => {
                  // Enter submits, like the "Nộp" button; ignored once answered.
                  if (e.key === 'Enter' && !e.nativeEvent.isComposing && !result) {
                    e.preventDefault()
                    void submit()
                  }
                }}
                placeholder="Điền từ còn thiếu"
                aria-label="Điền từ còn thiếu"
                autoFocus
              />
            )}

            {quiz.question_type === 'true_false' && (
              <div>
                {['true', 'false'].map((choice) => (
                  <button
                    key={choice}
                    className={`quiz-option${answer === choice ? ' selected' : ''}`}
                    onClick={() => setAnswer(choice)}
                  >
                    {choice === 'true' ? 'Đúng' : 'Sai'}
                  </button>
                ))}
              </div>
            )}

            {quiz.question_type === 'matching' && quiz.options && (
              <div>
                {(quiz.options as { left: string[]; right: string[] }).left.map((left) => (
                  <div key={left} style={{ marginBottom: 8 }}>
                    <label>{left}</label>
                    <select
                      value={matching[left] || ''}
                      onChange={(e) => setMatching((prev) => ({ ...prev, [left]: e.target.value }))}
                    >
                      <option value="">— chọn —</option>
                      {(quiz.options as { right: string[] }).right.map((right) => (
                        <option key={right} value={right}>
                          {right}
                        </option>
                      ))}
                    </select>
                  </div>
                ))}
              </div>
            )}

            {!result && <button className="btn primary" onClick={submit}>Nộp</button>}
          </>
        )}

        {result && (
          <div>
            {result.is_correct ? (
              <p style={{ color: '#1b5e34' }}>Chính xác!</p>
            ) : (
              <div>
                <p className="error-text">Chưa đúng.</p>
                {result.source_sentence && (
                  <p className="muted" style={{ fontSize: '0.9rem' }}>
                    Câu nguồn: <em>{result.source_sentence}</em>
                  </p>
                )}
              </div>
            )}

            {result.next_round && (
              <button className="btn primary" onClick={() => loadRound(result.next_round!)}>
                Thử vòng 2 (đổi dạng câu hỏi)
              </button>
            )}
            {result.done && <p className="muted">Đã hoàn tất 2 vòng cho đoạn này.</p>}
          </div>
        )}
      </div>
    </aside>
  )
}
