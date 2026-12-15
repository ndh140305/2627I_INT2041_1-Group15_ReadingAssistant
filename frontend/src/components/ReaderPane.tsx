import { useCallback, useRef } from 'react'

import type { Paragraph } from '../api/documents'

type Props = {
  paragraphs: Paragraph[]
  fontSize: number
  activeParagraphId: string | null
  highlightedParagraphId: string | null
  highlightedQuote?: string | null
  scrollRef?: (element: HTMLDivElement | null) => void
  onParagraphRef: (id: string, element: HTMLElement | null, wordCount: number) => void
  onParagraphClick: (paragraph: Paragraph) => void
  onOpenQuiz?: () => void
  quizTargetOrdinal?: number
}

function renderWithHighlight(text: string, quote: string | null | undefined) {
  if (!quote) return text
  const idx = text.indexOf(quote)
  if (idx !== -1) {
    return (
      <>
        {text.slice(0, idx)}
        <mark>{text.slice(idx, idx + quote.length)}</mark>
        {text.slice(idx + quote.length)}
      </>
    )
  }
  const normalizedQuote = quote.replace(/\s+/g, ' ').trim()
  const escaped = normalizedQuote.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/ /g, '\\s+')
  const match = new RegExp(escaped, 'i').exec(text)
  if (!match) return text
  return (
    <>
      {text.slice(0, match.index)}
      <mark>{match[0]}</mark>
      {text.slice(match.index + match[0].length)}
    </>
  )
}

const LEVEL_LABEL: Record<string, string> = {
  easy: 'Dễ',
  medium: 'Vừa',
  hard: 'Khó',
}

export default function ReaderPane({
  paragraphs,
  fontSize,
  activeParagraphId,
  highlightedParagraphId,
  highlightedQuote,
  scrollRef,
  onParagraphRef,
  onParagraphClick,
  onOpenQuiz,
  quizTargetOrdinal,
}: Props) {
  // One stable ref callback per paragraph. An inline `ref={(el) => ...}` is a new
  // function on every render, so React detaches (null) and re-attaches the same
  // element each time; the event SDK then counted every re-render as a re-read.
  const latestOnRef = useRef(onParagraphRef)
  latestOnRef.current = onParagraphRef
  const wordCounts = useRef(new Map<string, number>())
  const callbacks = useRef(new Map<string, (element: HTMLElement | null) => void>())
  const refFor = useCallback((paragraphId: string) => {
    let callback = callbacks.current.get(paragraphId)
    if (!callback) {
      callback = (element) =>
        latestOnRef.current(paragraphId, element, wordCounts.current.get(paragraphId) ?? 0)
      callbacks.current.set(paragraphId, callback)
    }
    return callback
  }, [])

  return (
    <div className="reader-pane" ref={scrollRef}>
      {paragraphs.length === 0 && <p className="muted">Tài liệu chưa có đoạn nào.</p>}
      {paragraphs.map((paragraph) => {
        const level = paragraph.intrinsic_level || ''
        const classes = ['paragraph', level]
        if (highlightedParagraphId === paragraph.id) classes.push('highlight')
        wordCounts.current.set(paragraph.id, paragraph.text.split(/\s+/).filter(Boolean).length)
        return (
          <article
            key={paragraph.id}
            className={classes.join(' ')}
            data-paragraph-id={paragraph.id}
            ref={refFor(paragraph.id)}
            onClick={() => onParagraphClick(paragraph)}
            style={{ cursor: 'pointer' }}
          >
            <div className="paragraph-header">
              <span>
                Đoạn {paragraph.ordinal + 1} · trang {paragraph.page_no}
              </span>
              {paragraph.is_prose && paragraph.intrinsic_level && (
                <span className={`badge ${level}`}>
                  {LEVEL_LABEL[level] || level}
                  {paragraph.intrinsic_score != null && ` · ${paragraph.intrinsic_score.toFixed(2)}`}
                </span>
              )}
              {!paragraph.is_prose && <span className="badge">không phải văn xuôi</span>}
              {activeParagraphId === paragraph.id && <span className="muted">· đang xem</span>}
            </div>
            <p style={{ fontSize }}>
              {highlightedParagraphId === paragraph.id
                ? renderWithHighlight(paragraph.text, highlightedQuote)
                : paragraph.text}
            </p>
          </article>
        )
      })}
      {paragraphs.length > 0 && onOpenQuiz && (
        <div className="card" style={{ marginTop: 28, textAlign: 'center' }}>
          <p className="muted" style={{ marginTop: 0, marginBottom: 12 }}>
            Hoàn tất đọc? Kiểm tra mức độ hiểu bài qua Quiz 2 vòng
            {quizTargetOrdinal != null ? ` (Đoạn ${quizTargetOrdinal + 1})` : ''}.
          </p>
          <button className="btn primary" onClick={onOpenQuiz}>
            Làm bài kiểm tra (Quiz)
          </button>
        </div>
      )}
    </div>
  )
}
