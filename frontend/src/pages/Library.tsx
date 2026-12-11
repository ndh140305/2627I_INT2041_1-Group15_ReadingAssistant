import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import UploadDropzone from '../components/UploadDropzone'
import { listDocuments, uploadDocument } from '../api/documents'

export default function Library() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const documents = useQuery({ queryKey: ['documents'], queryFn: () => listDocuments() })
  const upload = useMutation({
    mutationFn: ({ file, title }: { file: File; title?: string }) => uploadDocument(file, title),
    onSuccess: (result) => {
      void queryClient.invalidateQueries({ queryKey: ['documents'] })
      navigate(`/documents/${result.document_id}/status`)
    },
  })

  if (documents.isLoading) return <p>Đang tải thư viện…</p>
  if (documents.isError) return <div className="error-box">{documents.error.message}</div>
  return (
    <div>
      <h1>Thư viện</h1>
      <UploadDropzone onUpload={async (file, title) => {
        await upload.mutateAsync({ file, title })
      }} />
      {documents.data?.items.length === 0 ? (
        <p>Chưa có tài liệu nào…</p>
      ) : (
        <div className="document-grid">
          {documents.data?.items.map((document) => (
            <article className="card" key={document.id}>
              <h2>{document.title}</h2>
              <span className={`badge ${document.status}`}>{document.status}</span>
              {document.status === 'ready' ? (
                <button type="button" onClick={() => navigate(`/documents/${document.id}/read`)}>Đọc</button>
              ) : (
                <button type="button" onClick={() => navigate(`/documents/${document.id}/status`)}>Tiến trình</button>
              )}
            </article>
          ))}
        </div>
      )}
    </div>
  )
}
