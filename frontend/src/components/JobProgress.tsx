import type { JobStatus } from '../api/documents'

export default function JobProgress({ job }: { job: JobStatus }) {
  return (
    <div className="job-progress">
      <div className="progress"><span style={{ width: `${job.progress}%` }} /></div>
      <strong>{job.stage || job.status}</strong>
      <span>{job.progress}%</span>
      {job.error && <div className="error-box">{job.error}</div>}
    </div>
  )
}
