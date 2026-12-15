import type { Dashboard } from '../api/learning'

export default function DashboardCards({ data }: { data: Dashboard }) {
  const accuracy =
    data.quiz_accuracy == null ? '—' : `${Math.round(data.quiz_accuracy * 100)}%`
  const cards = [
    { label: 'Đoạn đã đọc', value: `${data.paragraphs_read}/${data.total_paragraphs}` },
    { label: 'Tỉ lệ đúng', value: accuracy },
    { label: 'Thuật ngữ đã tra', value: String(data.terms_looked_up) },
    { label: 'Đoạn chưa nắm', value: String(data.paragraphs_not_mastered) },
  ]
  return (
    <div className="cards-grid">
      {cards.map((card) => (
        <div className="metric" key={card.label}>
          <div className="value">{card.value}</div>
          <div className="label">{card.label}</div>
        </div>
      ))}
    </div>
  )
}
