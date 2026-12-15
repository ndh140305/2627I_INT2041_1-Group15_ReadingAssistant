import { useEffect, useRef, useState } from 'react'

import * as learningApi from '../api/learning'
import type { Quiz, QuizAnswer } from '../api/learning'
import { once } from '../lib/inflight'

type Props = {
  sessionId: string
  paragraphId: string
  paragraphOrdinal?: number
  onClose: () => void
  onRetryQuiz?: () => void
  onCompleted?: (paragraphId: string) => void
}

const QUIZ_ANSWER_PREFIX = 'ra.quiz.answer.'

type SavedSubmission = {
  answer?: string
  matching?: Record<string, string>
}

function saveSubmission(quizId: string, data: SavedSubmission) {
  try {
    window.sessionStorage.setItem(QUIZ_ANSWER_PREFIX + quizId, JSON.stringify(data))
  } catch {
    // ignore storage errors
  }
}

function loadSubmission(quizId: string): SavedSubmission | null {
  try {
    const raw = window.sessionStorage.getItem(QUIZ_ANSWER_PREFIX + quizId)
    return raw ? (JSON.parse(raw) as SavedSubmission) : null
  } catch {
    return null
  }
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

export default function QuizPanel({
  sessionId,
  paragraphId,
  paragraphOrdinal,
  onClose,
  onRetryQuiz,
  onCompleted,
}: Props) {
  const [quiz, setQuiz] = useState<Quiz | null>(null)
  const [answer, setAnswer] = useState<string>('')
  const [matching, setMatching] = useState<Record<string, string>>({})
  const [result, setResult] = useState<QuizAnswer | null>(null)
  const [restoredFromHistory, setRestoredFromHistory] = useState(false)
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const inputRef = useRef<HTMLInputElement | null>(null)

  async function loadRound(roundNo: number) {
    setLoading(true)
    setError(null)
    setResult(null)
    setRestoredFromHistory(false)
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
            const prevResult = answerFromExisting(picked)
            setResult(prevResult)
            if (prevResult) {
              setRestoredFromHistory(true)
              const saved = loadSubmission(picked.id)
              if (saved?.answer !== undefined) {
                setAnswer(saved.answer)
              } else if (picked.is_correct && picked.answer !== undefined && picked.answer !== null) {
                setAnswer(
                  picked.question_type === 'true_false'
                    ? String(picked.answer)
                    : formatCorrectAnswer(picked.answer),
                )
              }
              if (saved?.matching) setMatching(saved.matching)
              if (prevResult.done) onCompleted?.(paragraphId)
            }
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
    if (quiz.question_type === 'multiple_choice') return answer.length > 0
    if (quiz.question_type === 'matching' && quiz.options) {
      const left = (quiz.options as { left?: string[] }).left ?? []
      return left.length > 0 && left.every((k) => Boolean(matching[k]))
    }
    return false
  })()

  async function submit() {
    if (!quiz || !canSubmit) return
    const trimmed = answer.trim()
    let payload: unknown = trimmed
    if (quiz.question_type === 'matching') payload = matching
    if (quiz.question_type === 'true_false') payload = answer === 'true'
    setSubmitting(true)
    setError(null)
    try {
      const res = await learningApi.answerQuiz(quiz.id, payload)
      saveSubmission(quiz.id, {
        answer: quiz.question_type === 'fill_blank' ? trimmed : answer,
        matching: quiz.question_type === 'matching' ? matching : undefined,
      })
      if (quiz.question_type === 'fill_blank') setAnswer(trimmed)
      setResult(res)
      if (res.done) onCompleted?.(paragraphId)
    } catch (err) {
      setError((err as { detail?: string }).detail || 'Nộp đáp án thất bại')
    } finally {
      setSubmitting(false)
    }
  }

  const isLocked = Boolean(result) || submitting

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
        {restoredFromHistory && (
          <p className="muted" style={{ fontSize: '0.85rem', margin: 0 }}>
            Đang hiển thị kết quả bài làm đã nộp trước đó (chỉ xem).
          </p>
        )}
        {quiz && (
          <>
            <p>{quiz.question}</p>

            {quiz.question_type === 'fill_blank' && (
              <div>
                {result && (
                  <label htmlFor="quiz-fill-input">Đáp án bạn đã nộp (chỉ xem)</label>
                )}
                <input
                  id="quiz-fill-input"
                  ref={inputRef}
                  type="text"
                  value={answer}
                  readOnly={isLocked}
                  style={
                    isLocked
                      ? { background: 'var(--surface-2)', color: 'var(--ink-2)', cursor: 'default' }
                      : undefined
                  }
                  onChange={(e) => {
                    if (!isLocked) setAnswer(e.target.value)
                  }}
                  onKeyDown={(e) => {
                    if (e.key !== 'Escape') e.stopPropagation()
                    // Enter submits, like the "Nộp" button; ignored once answered.
                    if (e.key === 'Enter' && !e.nativeEvent.isComposing && canSubmit) {
                      e.preventDefault()
                      void submit()
                    }
                  }}
                  placeholder={result ? '(Đã nộp đáp án trước đó)' : 'Điền từ còn thiếu'}
                  aria-label="Điền từ còn thiếu"
                  autoFocus={!result}
                />
              </div>
            )}

            {quiz.question_type === 'multiple_choice' && quiz.options && (
              <div>
                {((quiz.options as { choices?: string[] }).choices ?? []).map((choice, idx) => {
                  const letter = String.fromCharCode(65 + idx)
                  const isSelected = answer === choice
                  const isCorrectChoice =
                    result != null &&
                    String(result.correct_answer ?? '')
                      .trim()
                      .toLowerCase() === choice.trim().toLowerCase()
                  const stateClass = result
                    ? isCorrectChoice
                      ? ' correct'
                      : isSelected && !result.is_correct
                        ? ' wrong'
                        : ''
                    : isSelected
                      ? ' selected'
                      : ''
                  return (
                    <button
                      key={choice}
                      type="button"
                      disabled={isLocked}
                      className={`quiz-option${stateClass}`}
                      onClick={() => setAnswer(choice)}
                    >
                      <strong>{letter}.</strong> {choice}
                    </button>
                  )
                })}
              </div>
            )}

            {quiz.question_type === 'true_false' && (
              <div>
                {['true', 'false'].map((choice) => (
                  <button
                    key={choice}
                    type="button"
                    disabled={isLocked}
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
                      disabled={isLocked}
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
                {result.correct_answer !== undefined && result.correct_answer !== null && (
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
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                  {onRetryQuiz && (
                    <button className="btn primary" onClick={onRetryQuiz}>
                      Làm lại (Tạo Quiz mới)
                    </button>
                  )}
                  <button className="btn" onClick={onClose}>
                    Đóng &amp; tiếp tục đọc
                  </button>
                </div>
              </>
            )}
          </div>
        )}
      </div>
    </aside>
  )
}
