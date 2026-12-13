type SignalRow = {
  paragraphId: string
  ordinal: number
  score: number | null
  dwellRatio: number
  threshold: number
  reason: string
}

type Props = {
  rows: SignalRow[]
  threshold: number
  focused: boolean
  tabVisible: boolean
  pending: number
}

export default function SignalOverlay({ rows, threshold, focused, tabVisible, pending }: Props) {
  return (
    <div className="overlay">
      <div style={{ fontWeight: 700, marginBottom: 6 }}>Debug tín hiệu (?debug=1)</div>
      <div>Ngưỡng hiện tại: {threshold}</div>
      <div>
        focus={String(focused)} · tab_visible={String(tabVisible)} · pending={pending}
      </div>
      <hr style={{ borderColor: '#334155' }} />
      {rows.length === 0 && <div>Chưa có tín hiệu đoạn nào.</div>}
      {rows.map((row) => (
        <div key={row.paragraphId} style={{ marginBottom: 6 }}>
          <div>
            Đoạn {row.ordinal + 1}: score={row.score ?? '—'} · dwell×{row.dwellRatio}
          </div>
          <div style={{ color: row.score != null && row.score >= row.threshold ? '#fca5a5' : '#94a3b8' }}>
            {row.score != null && row.score >= row.threshold ? '→ sẽ mở popup' : '→ dưới ngưỡng'}
            {row.reason ? ` (${row.reason})` : ''}
          </div>
        </div>
      ))}
    </div>
  )
}
