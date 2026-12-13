import type { Paragraph } from '../api/documents'

type Props = {
  paragraphs: Paragraph[]
  fontSize: number
  activeParagraphId: string | null
  highlightedParagraphId: string | null
  onParagraphRef: (id: string, element: HTMLElement | null, wordCount: number) => void
  onParagraphClick: (paragraph: Paragraph) => void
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
  onParagraphRef,
  onParagraphClick,
}: Props) {
  return (
    <div className="reader-pane">
      {paragraphs.length === 0 && <p className="muted">Tài liệu chưa có đoạn nào.</p>}
      {paragraphs.map((paragraph) => {
        const level = paragraph.intrinsic_level || ''
        const classes = ['paragraph', level]
        if (highlightedParagraphId === paragraph.id) classes.push('highlight')
        const wordCount = paragraph.text.split(/\s+/).filter(Boolean).length
        return (
          <article
            key={paragraph.id}
            className={classes.join(' ')}
            data-paragraph-id={paragraph.id}
            ref={(el) => onParagraphRef(paragraph.id, el, wordCount)}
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
            <p style={{ fontSize }}>{paragraph.text}</p>
          </article>
        )
      })}
    </div>
  )
}
