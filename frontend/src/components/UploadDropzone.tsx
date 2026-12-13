import { useRef, useState } from 'react'

type Props = {
  onUpload: (file: File, title?: string) => Promise<void>
  busy?: boolean
  error?: string | null
}

export default function UploadDropzone({ onUpload, busy, error }: Props) {
  const [drag, setDrag] = useState(false)
  const [file, setFile] = useState<File | null>(null)
  const [title, setTitle] = useState('')
  const inputRef = useRef<HTMLInputElement | null>(null)

  function pick(files: FileList | null) {
    if (!files || files.length === 0) return
    setFile(files[0])
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    if (!file) return
    await onUpload(file, title || undefined)
    setFile(null)
    setTitle('')
    if (inputRef.current) inputRef.current.value = ''
  }

  return (
    <form className="card stack" onSubmit={submit}>
      <h2 style={{ margin: 0 }}>Tải tài liệu lên</h2>
      <div
        className={`dropzone${drag ? ' drag' : ''}`}
        role="button"
        tabIndex={0}
        onClick={() => inputRef.current?.click()}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') inputRef.current?.click()
        }}
        onDragOver={(e) => {
          e.preventDefault()
          setDrag(true)
        }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => {
          e.preventDefault()
          setDrag(false)
          pick(e.dataTransfer.files)
        }}
      >
        {file ? (
          <p>
            Đã chọn: <strong>{file.name}</strong>
          </p>
        ) : (
          <p>Kéo–thả PDF vào đây hoặc bấm để chọn file</p>
        )}
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf,.pdf"
          hidden
          onChange={(e) => pick(e.target.files)}
        />
      </div>
      <div>
        <label htmlFor="doc-title">Tiêu đề (tuỳ chọn)</label>
        <input id="doc-title" value={title} onChange={(e) => setTitle(e.target.value)} />
      </div>
      {error && <p className="error-text">{error}</p>}
      <button className="btn primary" type="submit" disabled={!file || busy}>
        {busy ? 'Đang tải lên…' : 'Tải lên'}
      </button>
    </form>
  )
}
