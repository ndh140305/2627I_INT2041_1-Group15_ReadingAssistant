import { useEffect, useRef, useState } from 'react'

import * as learningApi from '../api/learning'
import type { Quiz, QuizAnswer } from '../api/learning'
import { once } from '../lib/inflight'

type Props = {
  sessionId: string
  paragraphId: string
  paragraphOrdinal?: number
  onClose: () => void
}

function formatCorrectAnswer(value: unknown): string {
  if (value === true || value === 'true') return 'Đúng'
  if (value === false || value === 'false') return 'Sai'
  if (value && typeof value === 'object') {
    return Object.entries(value as Record<string, unknown>)
      .map(([k, v]) => `${k} → ${String(v)}`)
      .join('; ')
  }
  return String(value ?? '')
}

function answerFromExisting(existing: Quiz): QuizAnswer | null {
  if (existing.is_correct === null) return null
  const nextRound = !existing.is_correct && existing.round_no === 1 ? 2 : null
  return {
    quiz_id: existing.id,
    is_correct: existing.is_correct,
    correct_answer: existing.answer,
    source_sentence: existing.source_sentence,
    next_round: nextRound,
    done: nextRound === null,
  }
}

export default function QuizPanel({ sessionId, paragraphId, paragraphOrdinal, onClose }: Props) {
  const [quiz, setQuiz] = useState<Quiz | null>(null)
  const [answer, setAnswer] = useState<string>('')
  const [matching, setMatching] = useState<Record<string, string>>({})
  const [result, setResult] = useState<QuizAnswer | null>(null)
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const inputRef = useRef<HTMLInputElement | null>(null)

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
      const apiErr = err as { status?: number; detail?: string }
      if (apiErr.status === 409) {
        try {
          const existingList = await learningApi.listQuizzes(sessionId, paragraphId)
          const picked =
            existingList.find((q) => q.round_no === roundNo) ??
            existingList[existingList.length - 1] ??
            null
          if (picked) {
            setQuiz(picked)
            setResult(answerFromExisting(picked))
            return
          }
        } catch {
          // fall through to show original error
        }
      }
      setError(apiErr.detail || 'Không tạo được câu hỏi')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadRound(1)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionId, paragraphId])

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [onClose])

  useEffect(() => {
    if (!loading && quiz?.question_type === 'fill_blank' && !result) {
      inputRef.current?.focus()
    }
  }, [loading, quiz?.id, quiz?.question_type, result])

  const canSubmit = (() => {
    if (!quiz || result || submitting) return false
    if (quiz.question_type === 'fill_blank') return answer.trim().length > 0
    if (quiz.question_type === 'true_false') return answer === 'true' || answer === 'false'
    if (quiz.question_type === 'matching' && quiz.options) {
      const left = (quiz.options as { left?: string[] }).left ?? []
      return left.length > 0 && left.every((k) => Boolean(matching[k]))
    }
    return false
  })()

  async function submit() {
    if (!quiz || !canSubmit) return
    let payload: unknown = answer.trim()
    if (quiz.question_type === 'matching') payload = matching
    if (quiz.question_type === 'true_false') payload = answer === 'true'
    setSubmitting(true)
    setError(null)
    try {
      const res = await learningApi.answerQuiz(quiz.id, payload)
      setResult(res)
    } catch (err) {
      setError((err as { detail?: string }).detail || 'Nộp đáp án thất bại')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <aside className="support-panel" role="dialog" aria-label="Câu hỏi kiểm tra">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <strong>
          Kiểm tra hiểu bài
          {paragraphOrdinal != null ? ` (Đoạn ${paragraphOrdinal + 1})` : ''} — vòng{' '}
          {quiz?.round_no ?? 1}
        </strong>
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
                ref={inputRef}
                type="text"
                value={answer}
                disabled={Boolean(result) || submitting}
                onChange={(e) => setAnswer(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key !== 'Escape') e.stopPropagation()
                  // Enter submits, like the "Nộp" button; ignored once answered.
                  if (e.key === 'Enter' && !e.nativeEvent.isComposing && canSubmit) {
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
                    type="button"
                    disabled={Boolean(result) || submitting}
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
                      disabled={Boolean(result) || submitting}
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

            {!result && (
              <button className="btn primary" disabled={!canSubmit} onClick={submit}>
                {submitting ? 'Đang nộp…' : 'Nộp'}
              </button>
            )}
          </>
        )}

        {result && (
          <div className="stack">
            {result.is_correct ? (
              <p style={{ color: '#1b5e34', fontWeight: 600 }}>Chính xác!</p>
            ) : (
              <div>
                <p className="error-text" style={{ fontWeight: 600 }}>
                  Chưa đúng.
                </p>
                {result.done && result.correct_answer !== undefined && result.correct_answer !== null && (
                  <p style={{ fontSize: '0.9rem' }}>
                    Đáp án đúng: <strong>{formatCorrectAnswer(result.correct_answer)}</strong>
                  </p>
                )}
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
            {result.done && (
              <>
                <p className="muted">Đã hoàn tất 2 vòng cho đoạn này.</p>
                <button className="btn" onClick={onClose}>
                  Đóng &amp; tiếp tục đọc
                </button>
              </>
            )}
          </div>
        )}
      </div>
    </aside>
  )
}
