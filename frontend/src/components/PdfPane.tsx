import { useEffect, useRef, useState } from 'react'
import { Document, Page, pdfjs } from 'react-pdf'
import 'react-pdf/dist/Page/AnnotationLayer.css'
import 'react-pdf/dist/Page/TextLayer.css'

import type { Paragraph } from '../api/documents'

pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  'pdfjs-dist/build/pdf.worker.min.mjs',
  import.meta.url,
).toString()

type Props = {
  fileUrl: string
  page: number
  zoom: number
  paragraphs: Paragraph[]
  activeParagraphId: string | null
  highlightedParagraphId: string | null
  onPageCount: (count: number) => void
}

type Size = { width: number; height: number }

/**
 * PDF pane rendered with react-pdf so a paragraph's `bbox` can be drawn directly
 * over the correct page (D4). Falls back to a plain message if the file fails.
 */
export default function PdfPane({
  fileUrl,
  page,
  zoom,
  paragraphs,
  activeParagraphId,
  highlightedParagraphId,
  onPageCount,
}: Props) {
  const containerRef = useRef<HTMLDivElement>(null)
  const [size, setSize] = useState<Size>({ width: 0, height: 0 })
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const element = containerRef.current
    if (!element) return
    const observer = new ResizeObserver((entries) => {
      const rect = entries[0]?.contentRect
      if (rect) setSize({ width: rect.width, height: rect.height })
    })
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  const pageParagraphs = paragraphs.filter((p) => p.page_no === page && p.bbox)

  return (
    <div className="reader-pane pdf-pane" ref={containerRef}>
      {error && <p className="error-text">{error}</p>}
      {size.width > 0 && (
        <Document
          file={fileUrl}
          onLoadSuccess={(info) => onPageCount(info.numPages)}
          onLoadError={() => setError('Không hiển thị được PDF, xem văn bản bên phải.')}
          loading={<p className="muted">Đang tải PDF…</p>}
        >
          <div className="pdf-page-wrap" style={{ position: 'relative' }}>
            <Page
              pageNumber={page}
              scale={zoom}
              renderAnnotationLayer={false}
              renderTextLayer={false}
              onRenderSuccess={() => undefined}
            />
            {pageParagraphs.map((paragraph) => {
              const box = paragraph.bbox
              if (!box) return null
              const isActive = paragraph.id === activeParagraphId
              const isHighlight = paragraph.id === highlightedParagraphId
              const colorClass = paragraph.intrinsic_level || ''
              return (
                <div
                  key={paragraph.id}
                  className={`pdf-bbox ${colorClass}${isActive ? ' active' : ''}${
                    isHighlight ? ' highlighted' : ''
                  }`}
                  title={`Đoạn ${paragraph.ordinal + 1}`}
                  style={{
                    left: `${(box.x0 / (box.page_width ?? 612)) * 100}%`,
                    top: `${(box.y0 / (box.page_height ?? 792)) * 100}%`,
                    width: `${((box.x1 - box.x0) / (box.page_width ?? 612)) * 100}%`,
                    height: `${((box.y1 - box.y0) / (box.page_height ?? 792)) * 100}%`,
                  }}
                />
              )
            })}
          </div>
        </Document>
      )}
    </div>
  )
}
