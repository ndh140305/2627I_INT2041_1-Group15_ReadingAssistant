import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'

import * as authApi from '../api/auth'
import * as docs from '../api/documents'
import type { DocumentItem, Paragraph } from '../api/documents'
import * as learningApi from '../api/learning'
import { useAuth } from '../auth/context'
import QuizPanel from '../components/QuizPanel'
import PdfPane from '../components/PdfPane'
import ReaderPane from '../components/ReaderPane'
import SignalOverlay from '../components/SignalOverlay'
import SupportPanel from '../components/SupportPanel'
import { EventSdk } from '../lib/events'
import { BehaviorSignals, describeSignals, thresholdForPopup, type SignalSnapshot } from '../lib/scoring'

// A reload of the reader resumes the session of this tab instead of opening a new
// one, so the dashboard is not split into one session per page load.
const SESSION_KEY_PREFIX = 'ra.session.'
const SESSION_RESUME_MS = 2 * 60 * 60 * 1000

async function openSession(documentId: string, adaptiveEnabled: boolean) {
  const key = SESSION_KEY_PREFIX + documentId
  const saved = window.sessionStorage.getItem(key)
  if (saved) {
    try {
      const session = await learningApi.getSession(saved)
      const age = Date.now() - new Date(session.started_at).getTime()
      if (
        session.document_id === documentId &&
        !session.ended_at &&
        age < SESSION_RESUME_MS &&
        session.adaptive_enabled === adaptiveEnabled
      ) {
        return { ...session, reused: true }
      }
    } catch {
      // gone or not ours: open a new one
    }
  }
  const session = await learningApi.createSession(documentId, adaptiveEnabled)
  window.sessionStorage.setItem(key, session.id)
  return { ...session, reused: false }
}

export default function Reader() {
  const { id } = useParams<{ id: string }>()
  const [searchParams] = useSearchParams()
  const debug = searchParams.get('debug') === '1'
  const initialAdaptive = searchParams.get('adaptive') !== '0'
  const { user, setUser } = useAuth()

  const [document, setDocument] = useState<DocumentItem | null>(null)
  const [paragraphs, setParagraphs] = useState<Paragraph[]>([])
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [adaptive, setAdaptive] = useState(initialAdaptive)
  const [fontSize, setFontSize] = useState(16)
  const [zoom, setZoom] = useState(1)
  const [page, setPage] = useState(1)
  const [pdfUrl, setPdfUrl] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [activeParagraphId, setActiveParagraphId] = useState<string | null>(null)
  const [highlightParagraphId, setHighlightParagraphId] = useState<string | null>(null)
  const [highlightQuote, setHighlightQuote] = useState<string | null>(null)

  const [popupParagraph, setPopupParagraph] = useState<Paragraph | null>(null)
  const [supportParagraphId, setSupportParagraphId] = useState<string | null>(null)
  const [quizParagraphId, setQuizParagraphId] = useState<string | null>(null)
  const [signals, setSignals] = useState<SignalSnapshot>({})
  const [threshold, setThreshold] = useState(user?.threshold ?? 4)

  const sdkRef = useRef<EventSdk | null>(null)
  const scrollContainerRef = useRef<HTMLDivElement | null>(null)
  const shownPopups = useRef<Set<string>>(new Set())
  const activePopupRef = useRef(false)
  const paragraphRefs = useRef<Map<string, HTMLElement>>(new Map())
  const wordCountsRef = useRef<Map<string, number>>(new Map())
  // Latest behaviour score per prose paragraph, to pick the highest one for the popup (C5).
  const latestScores = useRef<Map<string, number>>(new Map())
  const completedQuizzes = useRef<Set<string>>(new Set())

  // load document + paragraphs + open session + pdf blob
  useEffect(() => {
    if (!id) return
    let active = true
    ;(async () => {
      try {
        const [doc, paragraphList] = await Promise.all([
          docs.getDocument(id),
          docs.listParagraphs(id),
        ])
        if (!active) return
        setDocument(doc)
        setParagraphs(paragraphList.items)
        const session = await openSession(id, initialAdaptive)
        if (!active) return
        setSessionId(session.id)
        setAdaptive(session.adaptive_enabled)
        setThreshold(session.reused ? (user?.threshold ?? session.initial_threshold) : session.initial_threshold)
        const blob = await docs.fetchPdfBlob(id)
        if (active) setPdfUrl(URL.createObjectURL(blob))
      } catch (err) {
        if (active) setError((err as { detail?: string }).detail || 'Không tải được tài liệu')
      }
    })()
    return () => {
      active = false
    }
    // Load once per document; threshold changes must NOT re-open the session.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id])

  useEffect(() => {
    return () => {
      if (pdfUrl) URL.revokeObjectURL(pdfUrl)
    }
  }, [pdfUrl])

  // event SDK lifecycle. Keyed on the user id and reading speed, not the user
  // object: saving the threshold after a popup replaces the user object, and the
  // SDK must not be torn down (and lose its dwell/revisit state) for that.
  const userId = user?.id
  const readingSpeedWpm = user?.reading_speed_wpm
  useEffect(() => {
    if (!sessionId || !userId) return
    const sdk = new EventSdk({
      sessionId,
      readingSpeedWpm: readingSpeedWpm ?? 230,
      onDwellProgress: (paragraphId, payload) => {
        evaluateRef.current(paragraphId, payload.ratio)
      },
      onDwell: (paragraphId, payload) => {
        evaluateRef.current(paragraphId, payload.ratio)
      },
    })
    sdkRef.current = sdk
    sdk.setScrollElement(scrollContainerRef.current)
    // Paragraphs rendered before this SDK existed (or under a previous one) are
    // not re-attached by React, so observe them explicitly.
    for (const [paragraphId, element] of paragraphRefs.current) {
      sdk.observeParagraph(paragraphId, element, wordCountsRef.current.get(paragraphId) ?? 0)
    }
    return () => {
      sdk.dispose()
      sdkRef.current = null
    }
  }, [sessionId, userId, readingSpeedWpm])

  /**
   * Score a paragraph from ALL live behaviour signals (not just dwell) and fire
   * the support popup when it crosses the user's threshold (C4/C5, D-33).
   */
  const evaluateParagraph = useCallback(
    (paragraphId: string, dwellRatio: number) => {
      if (!adaptive) return
      const paragraph = paragraphs.find((p) => p.id === paragraphId)
      // Headings, author lines, captions have no support content and a tiny
      // expected reading time, so they hit the dwell cap at once: never score them.
      if (!paragraph || !paragraph.is_prose) return
      const live = sdkRef.current?.liveState
      const revisits = Math.min(live?.revisits.get(paragraphId) ?? 0, 2)
      const selections = Math.min(live?.selections.get(paragraphId)?.count ?? 0, 2)
      const fontIncrease = Math.min(live?.fontIncreases ?? 0, 2)
      const tabHidden = live?.hasVisibleParagraphs
        ? Math.min(live.tabHiddenDuringReading, 2)
        : 0
      const options = {
        dwellRatio,
        repeatRead: revisits,
        reselect: selections,
        tabHidden,
        fontIncrease,
      }
      const signal = new BehaviorSignals(paragraph.intrinsic_score, options)
      const willOpen = thresholdForPopup(signal, threshold)
      if (debug) {
        const reason = describeSignals(options) || 'không tín hiệu hành vi'
        console.debug(
          `[adaptive] đoạn ${paragraph.ordinal + 1} · score=${signal.score} · ngưỡng=${threshold} · ${reason}` +
            ` → ${willOpen ? 'đủ ngưỡng' : 'dưới ngưỡng'}`,
        )
      }
      setSignals((prev) => ({
        ...prev,
        [paragraphId]: { score: signal.score, dwellRatio, reason: describeSignals(options) },
      }))
      latestScores.current.set(paragraphId, signal.score)
      if (activePopupRef.current || !willOpen) return
      // C5: at most one popup at a time, once per paragraph, and for the
      // highest-scoring paragraph over the threshold, not the first one to cross it.
      let best: { id: string; score: number } | null = null
      for (const [candidateId, score] of latestScores.current) {
        if (shownPopups.current.has(candidateId) || score < threshold) continue
        if (!best || score > best.score) best = { id: candidateId, score }
      }
      const target = best && paragraphs.find((p) => p.id === best.id)
      if (!target) return
      activePopupRef.current = true
      shownPopups.current.add(target.id)
      setPopupParagraph(target)
    },
    [adaptive, paragraphs, threshold, debug],
  )

  // Keep the SDK callback pointing at the newest closure (threshold/paragraphs change often).
  const evaluateRef = useRef(evaluateParagraph)
  useEffect(() => {
    evaluateRef.current = evaluateParagraph
  }, [evaluateParagraph])

  const handleParagraphRef = useCallback((paragraphId: string, element: HTMLElement | null, wordCount: number) => {
    if (!element) {
      sdkRef.current?.unobserveParagraph(paragraphId)
      paragraphRefs.current.delete(paragraphId)
      return
    }
    if (paragraphRefs.current.get(paragraphId) === element) return
    paragraphRefs.current.set(paragraphId, element)
    wordCountsRef.current.set(paragraphId, wordCount)
    sdkRef.current?.observeParagraph(paragraphId, element, wordCount)
  }, [])

  function handleParagraphClick(paragraph: Paragraph) {
    setActiveParagraphId(paragraph.id)
    if (paragraph.page_no !== page) setPage(paragraph.page_no)
  }

  async function persistThreshold(next: number) {
    const clamped = Math.max(3, Math.min(8, next))
    setThreshold(clamped)
    if (user) setUser({ ...user, threshold: clamped })
    try {
      const updated = await authApi.updateProfile({ threshold: clamped })
      if (user) setUser({ ...user, ...updated })
    } catch {
      // Non-critical: the local threshold still applies for this session.
    }
  }

  function respondPopup(decision: 'yes' | 'no' | 'skip') {
    const paragraph = popupParagraph
    setPopupParagraph(null)
    activePopupRef.current = false
    if (!paragraph) return
    if (decision === 'yes') {
      // Reader said "hard/wants help": lower the threshold so support appears sooner.
      void persistThreshold(threshold - 1)
      setSupportParagraphId(paragraph.id)
    } else if (decision === 'no') {
      void persistThreshold(threshold + 1)
    }
    // skip: keep threshold, do not change it
  }

  function handleFontChange(delta: number) {
    setFontSize((size) => {
      const next = Math.max(12, Math.min(28, size + delta))
      sdkRef.current?.notifyFontResize(next)
      return next
    })
  }

  function handleZoomChange(delta: number) {
    setZoom((z) => {
      const next = Math.max(0.5, Math.min(2, Math.round((z + delta) * 100) / 100))
      sdkRef.current?.notifyZoom(next)
      return next
    })
  }

  const handleScrollRef = useCallback((element: HTMLDivElement | null) => {
    scrollContainerRef.current = element
    sdkRef.current?.setScrollElement(element)
  }, [])

  async function handleToggleAdaptive() {
    const next = !adaptive
    setAdaptive(next)
    if (!next) {
      setPopupParagraph(null)
      activePopupRef.current = false
    }
    if (!id) return
    try {
      const nextSession = await learningApi.createSession(id, next)
      window.sessionStorage.setItem(SESSION_KEY_PREFIX + id, nextSession.id)
      setSessionId(nextSession.id)
      shownPopups.current.clear()
      latestScores.current.clear()
    } catch {
      // Keep local adaptive toggle active even if session switch fails
    }
  }

  function handleCitationClick(quote: string) {
    const norm = (s: string) => s.replace(/\s+/g, ' ').trim().toLowerCase()
    const targetQuote = norm(quote)
    const match =
      paragraphs.find((p) => p.text.includes(quote)) ??
      paragraphs.find((p) => norm(p.text).includes(targetQuote))
    if (match) {
      setHighlightParagraphId(match.id)
      setHighlightQuote(quote)
      if (match.page_no !== page) setPage(match.page_no)
      const element = paragraphRefs.current.get(match.id)
      element?.scrollIntoView({ behavior: 'smooth', block: 'center' })
      window.setTimeout(() => {
        setHighlightParagraphId(null)
        setHighlightQuote(null)
      }, 3000)
    }
  }

  const activeParagraph = paragraphs.find((p) => p.id === activeParagraphId) ?? null
  const isGoodQuizParagraph = (p: Paragraph) =>
    p.is_prose && !/@/.test(p.text) && p.text.split(/\s+/).filter(Boolean).length >= 15

  const quizTargetParagraph = (() => {
    if (activeParagraph && isGoodQuizParagraph(activeParagraph)) return activeParagraph
    const goodProse = paragraphs.filter(isGoodQuizParagraph)
    if (goodProse.length > 0) {
      if (activeParagraph) {
        const after = goodProse.find((p) => p.ordinal >= activeParagraph.ordinal)
        if (after) return after
        return goodProse[goodProse.length - 1]
      }
      return goodProse[0]
    }
    if (activeParagraph?.is_prose) return activeParagraph
    return paragraphs.find((p) => p.is_prose) ?? null
  })()

  function handleOpenQuiz() {
    if (!quizTargetParagraph || !sessionId) return
    setPopupParagraph(null)
    activePopupRef.current = false
    setSupportParagraphId(null)
    setActiveParagraphId(quizTargetParagraph.id)
    setQuizParagraphId(quizTargetParagraph.id)
  }

  async function handleRetryQuiz() {
    if (!id || !quizParagraphId) return
    const goodProse = paragraphs.filter(isGoodQuizParagraph)
    const currentIdx = goodProse.findIndex((p) => p.id === quizParagraphId)
    // Prefer moving to the next unquizzed prose paragraph in the document.
    if (goodProse.length > 1 && currentIdx !== -1) {
      for (let step = 1; step < goodProse.length; step += 1) {
        const candidate = goodProse[(currentIdx + step) % goodProse.length]
        if (!completedQuizzes.current.has(candidate.id)) {
          setActiveParagraphId(candidate.id)
          if (candidate.page_no !== page) setPage(candidate.page_no)
          setQuizParagraphId(candidate.id)
          return
        }
      }
    }
    // Otherwise start a fresh reading session so the user can retake the quiz cleanly.
    try {
      const fresh = await learningApi.createSession(id, adaptive)
      window.sessionStorage.setItem(SESSION_KEY_PREFIX + id, fresh.id)
      completedQuizzes.current.clear()
      setSessionId(fresh.id)
    } catch {
      // ignore session error
    }
  }

  const overlayRows = useMemo(
    () =>
      paragraphs.map((p) => {
        const snapshot = signals[p.id]
        return {
          paragraphId: p.id,
          ordinal: p.ordinal,
          score: snapshot?.score ?? null,
          dwellRatio: snapshot?.dwellRatio ?? 0,
          threshold,
          reason: snapshot?.reason ?? '',
        }
      }),
    [paragraphs, signals, threshold],
  )
  if (error) {
    return (
      <main className="page">
        <p className="error-text">{error}</p>
        <Link className="btn" to="/library">
          ← Về thư viện
        </Link>
      </main>
    )
  }

  return (
    <div className="reader-shell">
      <div className="reader-toolbar">
        <Link className="btn" to="/library">
          ← Quay lại
        </Link>
        <strong>{document?.title ?? 'Đang tải…'}</strong>
        <button
          className={`btn${adaptive ? ' active-toggle' : ''}`}
          onClick={() => void handleToggleAdaptive()}
          aria-pressed={adaptive}
        >
          Adaptive: {adaptive ? 'Bật' : 'Tắt'}
        </button>
        <button
          className="btn"
          disabled={!activeParagraph?.is_prose || !sessionId}
          title={
            activeParagraph?.is_prose
              ? 'Mở tóm tắt và diễn giải cho đoạn đang xem'
              : 'Bấm chọn một đoạn văn xuôi để xem hỗ trợ'
          }
          onClick={() => activeParagraph && setSupportParagraphId(activeParagraph.id)}
        >
          Hỗ trợ đoạn này
        </button>
        <button
          className="btn primary"
          disabled={!quizTargetParagraph || !sessionId}
          title={
            quizTargetParagraph
              ? `Làm bài kiểm tra 2 vòng cho Đoạn ${quizTargetParagraph.ordinal + 1}`
              : 'Tài liệu chưa có đoạn văn xuôi để tạo quiz'
          }
          onClick={handleOpenQuiz}
        >
          Làm bài kiểm tra (Quiz)
        </button>
        <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
          <span className="muted">Cỡ chữ</span>
          <button className="btn" onClick={() => handleFontChange(-1)} aria-label="Giảm cỡ chữ">
            A-
          </button>
          <button className="btn" onClick={() => handleFontChange(1)} aria-label="Tăng cỡ chữ">
            A+
          </button>
        </div>
        <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
          <span className="muted">Zoom PDF</span>
          <button className="btn" onClick={() => handleZoomChange(-0.25)}>
            −
          </button>
          <span>{Math.round(zoom * 100)}%</span>
          <button className="btn" onClick={() => handleZoomChange(0.25)}>
            +
          </button>
        </div>
        <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
          <span className="muted">Trang</span>
          <button className="btn" onClick={() => setPage((p) => Math.max(1, p - 1))}>
            ‹
          </button>
          <span>
            {page}/{document?.num_pages ?? '?'}
          </span>
          <button
            className="btn"
            onClick={() => setPage((p) => Math.min(document?.num_pages ?? p + 1, p + 1))}
          >
            ›
          </button>
        </div>
      </div>

      <div className="reader">
        {pdfUrl ? (
          <PdfPane
            fileUrl={pdfUrl}
            page={page}
            zoom={zoom}
            paragraphs={paragraphs}
            activeParagraphId={activeParagraphId}
            highlightedParagraphId={highlightParagraphId}
            onPageCount={(count) => setDocument((d) => (d ? { ...d, num_pages: count } : d))}
          />
        ) : (
          <div className="reader-pane pdf-pane">
            <p className="muted">Đang tải PDF…</p>
          </div>
        )}
        <ReaderPane
          paragraphs={paragraphs}
          fontSize={fontSize}
          activeParagraphId={activeParagraphId}
          highlightedParagraphId={highlightParagraphId}
          highlightedQuote={highlightQuote}
          scrollRef={handleScrollRef}
          onParagraphRef={handleParagraphRef}
          onParagraphClick={handleParagraphClick}
          onOpenQuiz={quizTargetParagraph && sessionId ? handleOpenQuiz : undefined}
          quizTargetOrdinal={quizTargetParagraph?.ordinal}
        />
      </div>

      {popupParagraph && (
        <div className="popup" role="dialog" aria-label="Gợi ý hỗ trợ">
          <p style={{ marginTop: 0 }}>
            <strong>Đoạn {popupParagraph.ordinal + 1}</strong> có vẻ khó. Bạn cần hỗ trợ?
          </p>
          <div className="popup-actions">
            <button className="btn primary" onClick={() => respondPopup('yes')}>
              Có
            </button>
            <button className="btn" onClick={() => respondPopup('no')}>
              Không
            </button>
            <button className="btn" onClick={() => respondPopup('skip')}>
              Bỏ qua
            </button>
          </div>
        </div>
      )}

      {supportParagraphId && sessionId && (
        <SupportPanel
          sessionId={sessionId}
          paragraphId={supportParagraphId}
          onClose={() => setSupportParagraphId(null)}
          onOpenQuiz={() => {
            const targetId = supportParagraphId
            setSupportParagraphId(null)
            setQuizParagraphId(targetId)
          }}
          onCitationClick={handleCitationClick}
        />
      )}

      {quizParagraphId && sessionId && (
        <QuizPanel
          sessionId={sessionId}
          paragraphId={quizParagraphId}
          paragraphOrdinal={paragraphs.find((p) => p.id === quizParagraphId)?.ordinal}
          onClose={() => setQuizParagraphId(null)}
          onRetryQuiz={() => void handleRetryQuiz()}
          onCompleted={(pid) => completedQuizzes.current.add(pid)}
        />
      )}

      {debug && (
        <SignalOverlay
          rows={overlayRows}
          threshold={threshold}
          focused={sdkRef.current?.debugState.focused ?? true}
          tabVisible={sdkRef.current?.debugState.tabVisible ?? true}
          pending={sdkRef.current?.debugState.pending ?? 0}
        />
      )}
    </div>
  )
}

