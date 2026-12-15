import { postEvents } from '../api/learning'
import type { EventPayload } from '../api/learning'

const MAX_BATCH = 200
const FLUSH_INTERVAL_MS = 5000
const PROGRESS_TICK_MS = 1000
// docs plan C3: dwell beyond 4x the expected reading time is not more informative.
const DWELL_CAP_RATIO = 4
// Ratio milestones that are reported while the paragraph is still on screen, so a
// reader who is stuck gets the popup without having to scroll away first.
const DWELL_MILESTONES = [1, 1.5, 2.5, 3.5]

type ParagraphHandle = {
  paragraphId: string
  element: HTMLElement
  wordCount: number
}

export type EventSdkOptions = {
  sessionId: string
  readingSpeedWpm: number
  /** Called when a paragraph's live reading time crosses each ratio milestone. */
  onDwellProgress?: (paragraphId: string, payload: { dwellMs: number; baselineMs: number; ratio: number }) => void
  /** Called when a paragraph leaves the viewport (final dwell). */
  onDwell?: (paragraphId: string, payload: { dwellMs: number; baselineMs: number; ratio: number }) => void
}

/**
 * Collects reading-behaviour events and flushes them in atomic batches.
 * Implements docs/CONTRACTS/events.md: visibility, scroll, focus, tab, selection,
 * repeat_read, font_resize, zoom, dwell.
 */
export class EventSdk {
  private options: EventSdkOptions
  private queue: EventPayload[] = []
  private offlineQueue: EventPayload[] = []
  private timer: number | null = null
  private observer: IntersectionObserver | null = null
  private paragraphs = new Map<string, ParagraphHandle>()
  private visibleSince = new Map<string, number>()
  private viewportRatios = new Map<string, number>()
  private lastScrollPct = 0
  private focused = true
  private tabVisible = true
  private lastFontPx = 16
  private lastZoom = 1
  private disposed = false
  private progressTimer: number | null = null
  private milestoneReached = new Map<string, number>()
  /** How many times each paragraph was left and re-entered the viewport. */
  private revisitCount = new Map<string, number>()
  private seenParagraphs = new Set<string>()
  private currentlyVisible = new Set<string>()
  private scrollElement: HTMLElement | null = null
  private selectionCounts = new Map<string, { count: number; text: string }>()
  private fontIncreases = 0
  private tabHiddenDuringReading = 0

  constructor(options: EventSdkOptions) {
    this.options = options
    this.timer = window.setInterval(() => this.flush(), FLUSH_INTERVAL_MS)
    this.progressTimer = window.setInterval(() => this.tickProgress(), PROGRESS_TICK_MS)
    this.bindGlobal()
  }

  /** Live dwell reporting for paragraphs that are currently on screen (C4/C5). */
  private tickProgress() {
    if (this.disposed || this.visibleSince.size === 0) return
    if (!this.focused || !this.tabVisible) return
    const now = Date.now()
    for (const [paragraphId, start] of this.visibleSince) {
      if ((this.viewportRatios.get(paragraphId) ?? 0) < 0.3) continue
      const handle = this.paragraphs.get(paragraphId)
      const baselineMs = this.baselineMsFor(handle?.wordCount ?? 0)
      if (baselineMs <= 0) continue
      const dwellMs = now - start
      const ratio = Math.min(DWELL_CAP_RATIO, dwellMs / baselineMs)
      const reached = this.milestoneReached.get(paragraphId) ?? 0
      const next = DWELL_MILESTONES.find((m) => ratio >= m && m > reached)
      if (next == null) continue
      this.milestoneReached.set(paragraphId, next)
      this.options.onDwellProgress?.(paragraphId, {
        dwellMs,
        baselineMs,
        ratio: Math.round(ratio * 100) / 100,
      })
    }
  }

  private bindGlobal() {
    window.addEventListener('focus', this.handleFocus)
    window.addEventListener('blur', this.handleBlur)
    document.addEventListener('visibilitychange', this.handleVisibility)
    window.addEventListener('scroll', this.handleScroll, { passive: true })
    window.addEventListener('online', this.handleOnline)
    document.addEventListener('selectionchange', this.handleSelectionChange)
  }

  /** Detect text the reader highlighted inside a paragraph (a struggle signal). */
  private handleSelectionChange = () => {
    if (this.disposed) return
    const selection = window.getSelection()
    if (!selection || selection.isCollapsed) return
    const text = selection.toString().trim()
    if (text.length < 3) return
    const node = selection.anchorNode
    const element = node instanceof Element ? node : node?.parentElement
    const paragraphId = element?.closest('[data-paragraph-id]')?.getAttribute('data-paragraph-id')
    if (!paragraphId) return
    const info = this.selectionCounts.get(paragraphId) ?? { count: 0, text: '' }
    // Debounce: the same text fires many selectionchange events while dragging.
    if (info.text === text) return
    this.selectionCounts.set(paragraphId, { count: info.count + 1, text })
    this.notifySelection(paragraphId, text, 0, text.length)
  }

  private handleFocus = () => {
    this.focused = true
    this.push({ type: 'focus', paragraph_id: null, value: {} })
  }

  private handleBlur = () => {
    this.focused = false
    this.push({ type: 'blur', paragraph_id: null, value: {} })
  }

  private handleVisibility = () => {
    this.tabVisible = !document.hidden
    // Leaving the tab while a paragraph is on screen is a struggle signal.
    if (!this.tabVisible && this.visibleSince.size > 0) this.tabHiddenDuringReading += 1
    this.push({
      type: this.tabVisible ? 'tab_visible' : 'tab_hidden',
      paragraph_id: null,
      value: {},
    })
  }

  setScrollElement(element: HTMLElement | null) {
    if (this.scrollElement === element) return
    if (this.scrollElement) {
      this.scrollElement.removeEventListener('scroll', this.handleScroll)
    }
    this.scrollElement = element
    if (this.scrollElement && !this.disposed) {
      this.scrollElement.addEventListener('scroll', this.handleScroll, { passive: true })
    }
  }

  private handleScroll = () => {
    const el = this.scrollElement
    let scrollPct = 0
    let viewportPct = 1
    if (el) {
      const scrollable = el.scrollHeight - el.clientHeight
      scrollPct = scrollable > 0 ? Math.min(1, Math.max(0, el.scrollTop / scrollable)) : 0
      viewportPct = Math.min(1, el.clientHeight / Math.max(1, el.scrollHeight))
    } else {
      const doc = document.documentElement
      const scrollable = doc.scrollHeight - window.innerHeight
      scrollPct = scrollable > 0 ? Math.min(1, Math.max(0, window.scrollY / scrollable)) : 0
      viewportPct = Math.min(1, window.innerHeight / Math.max(1, doc.scrollHeight))
    }
    const progress = Math.abs(scrollPct - this.lastScrollPct)
    if (progress >= 0.02) {
      this.lastScrollPct = scrollPct
      this.push({
        type: 'scroll',
        paragraph_id: null,
        value: { scroll_pct: round(scrollPct), viewport_pct: round(viewportPct) },
      })
    }
  }

  private handleOnline = () => {
    if (this.offlineQueue.length) {
      this.queue.push(...this.offlineQueue)
      this.offlineQueue = []
      void this.flush()
    }
  }

  observeParagraph(paragraphId: string, element: HTMLElement, wordCount: number) {
    this.paragraphs.set(paragraphId, { paragraphId, element, wordCount })
    if (!this.observer) {
      this.observer = new IntersectionObserver(
        (entries) => {
          for (const entry of entries) {
            const id = entry.target.getAttribute('data-paragraph-id')
            if (!id) continue
            const ratio = Math.round(entry.intersectionRatio * 100) / 100
            this.viewportRatios.set(id, ratio)
            this.push({
              type: 'visibility',
              paragraph_id: id,
              value: { visible: entry.isIntersecting, ratio },
            })
            if (entry.intersectionRatio >= 0.5) {
              if (!this.currentlyVisible.has(id)) {
                this.visibleSince.set(id, Date.now())
                this.milestoneReached.delete(id)
                // Re-entering a paragraph already seen earlier = re-read signal.
                if (this.seenParagraphs.has(id)) {
                  const count = (this.revisitCount.get(id) ?? 0) + 1
                  this.revisitCount.set(id, count)
                  this.notifyRepeatRead(id, 0, count)
                }
                this.seenParagraphs.add(id)
                this.currentlyVisible.add(id)
              }
            } else {
              this.currentlyVisible.delete(id)
              this.finalizeDwell(id)
            }
          }
        },
        { threshold: [0, 0.25, 0.5, 0.75, 1] },
      )
    }
    this.observer.observe(element)
  }

  unobserveParagraph(paragraphId: string) {
    const handle = this.paragraphs.get(paragraphId)
    if (handle && this.observer) this.observer.unobserve(handle.element)
    this.finalizeDwell(paragraphId)
    this.paragraphs.delete(paragraphId)
  }

  notifySelection(paragraphId: string, text: string, charStart: number, charEnd: number, sentenceOrdinal?: number) {
    this.push({
      type: 'selection',
      paragraph_id: paragraphId,
      value: { text, char_start: charStart, char_end: charEnd, sentence_ordinal: sentenceOrdinal },
    })
  }

  notifyRepeatRead(paragraphId: string, sentenceOrdinal: number, count: number) {
    this.push({
      type: 'repeat_read',
      paragraph_id: paragraphId,
      value: { sentence_ordinal: sentenceOrdinal, count },
    })
  }

  notifyFontResize(fontPx: number) {
    if (fontPx > this.lastFontPx) this.fontIncreases += 1
    this.lastFontPx = fontPx
    this.push({ type: 'font_resize', paragraph_id: null, value: { font_px: Math.round(fontPx) } })
  }

  notifyZoom(zoom: number) {
    this.lastZoom = zoom
    this.push({ type: 'zoom', paragraph_id: null, value: { zoom } })
  }

  notifyAbandon(paragraphId: string, progressPct: number) {
    this.push({ type: 'abandon', paragraph_id: paragraphId, value: { progress_pct: round(progressPct) } })
  }

  baselineMsFor(wordCount: number): number {
    const wpm = Math.max(120, Math.min(350, this.options.readingSpeedWpm || 230))
    return Math.round((wordCount / wpm) * 60000)
  }

  private finalizeDwell(paragraphId: string) {
    const start = this.visibleSince.get(paragraphId)
    if (start == null) return
    this.visibleSince.delete(paragraphId)
    const handle = this.paragraphs.get(paragraphId)
    const wordCount = handle?.wordCount ?? 0
    const dwellMs = Date.now() - start
    const baselineMs = this.baselineMsFor(wordCount)
    const rawRatio = baselineMs > 0 ? dwellMs / baselineMs : 0
    const ratio = Math.min(DWELL_CAP_RATIO, Math.round(rawRatio * 100) / 100)
    const noisy = !this.focused || !this.tabVisible || (this.viewportRatios.get(paragraphId) ?? 0) < 0.3
    if (noisy) return
    this.push({
      type: 'dwell',
      paragraph_id: paragraphId,
      value: { dwell_ms: dwellMs, baseline_ms: baselineMs, ratio },
    })
    this.options.onDwell?.(paragraphId, { dwellMs, baselineMs, ratio })
  }

  private push(event: EventPayload) {
    if (this.disposed) return
    this.queue.push({ ...event, occurred_at: new Date().toISOString() })
    if (this.queue.length >= MAX_BATCH) void this.flush()
  }

  async flush(): Promise<void> {
    if (!this.queue.length) return
    const batch = this.queue.splice(0, this.queue.length)
    try {
      await postEvents(this.options.sessionId, batch)
    } catch {
      this.offlineQueue.push(...batch)
      if (this.offlineQueue.length > 1000) this.offlineQueue.splice(0, this.offlineQueue.length - 1000)
    }
  }

  get debugState() {
    return {
      focused: this.focused,
      tabVisible: this.tabVisible,
      lastFontPx: this.lastFontPx,
      lastZoom: this.lastZoom,
      viewportRatios: Object.fromEntries(this.viewportRatios),
      pending: this.queue.length,
    }
  }

  dispose() {
    this.disposed = true
    if (this.timer != null) window.clearInterval(this.timer)
    if (this.progressTimer != null) window.clearInterval(this.progressTimer)
    this.observer?.disconnect()
    window.removeEventListener('focus', this.handleFocus)
    window.removeEventListener('blur', this.handleBlur)
    document.removeEventListener('visibilitychange', this.handleVisibility)
    if (this.scrollElement) {
      this.scrollElement.removeEventListener('scroll', this.handleScroll)
      this.scrollElement = null
    }
    window.removeEventListener('scroll', this.handleScroll)
    window.removeEventListener('online', this.handleOnline)
    document.removeEventListener('selectionchange', this.handleSelectionChange)
    void this.flush()
  }

  /** Live signals consumed by the scoring model (D-33). */
  get liveState() {
    return {
      focused: this.focused,
      tabVisible: this.tabVisible,
      viewportRatios: this.viewportRatios,
      lastFontPx: this.lastFontPx,
      lastZoom: this.lastZoom,
      selections: new Map(this.selectionCounts),
      revisits: new Map(this.revisitCount),
      fontIncreases: this.fontIncreases,
      tabHiddenDuringReading: this.tabHiddenDuringReading,
      hasVisibleParagraphs: this.visibleSince.size > 0,
    }
  }
}

function round(value: number): number {
  return Math.round(value * 100) / 100
}
