import { useState, type DragEvent } from 'react'

type Props = {
  onUpload: (file: File, title?: string) => Promise<void>
}

export default function UploadDropzone({ onUpload }: Props) {
  const [file, setFile] = useState<File | null>(null)
  const [title, setTitle] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const submit = async () => {
    if (!file) return
    setBusy(true)
    setError('')
    try {
      await onUpload(file, title || undefined)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Tải lên thất bại')
    } finally {
      setBusy(false)
    }
  }

  const onDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault()
    setFile(event.dataTransfer.files[0] || null)
  }

  return (
    <section className="card">
      <div className="dropzone" onDragOver={(event) => event.preventDefault()} onDrop={onDrop}>
        <input type="file" accept="application/pdf" onChange={(event) => setFile(event.target.files?.[0] || null)} />
        <p>{file ? file.name : 'Kéo thả PDF hoặc chọn tệp'}</p>
      </div>
      <label>Tiêu đề (tuỳ chọn)<input value={title} onChange={(event) => setTitle(event.target.value)} /></label>
      {error && <div className="error-box">{error}</div>}
      <button type="button" disabled={!file || busy} onClick={() => void submit()}>
        {busy ? 'Đang tải lên…' : 'Tải lên'}
      </button>
    </section>
  )
}
