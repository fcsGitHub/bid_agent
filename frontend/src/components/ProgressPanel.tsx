import { Progress, Alert, Typography } from 'antd'
import type { TaskProgress } from '../types'
import StatusBadge from './StatusBadge'
import type { TaskRecord } from '../types'

interface Props {
  progress: TaskProgress | null
}

export default function ProgressPanel({ progress }: Props) {
  if (!progress) return null

  return (
    <div style={{ marginTop: 16 }}>
      <div style={{ marginBottom: 8, display: 'flex', alignItems: 'center', gap: 8 }}>
        <StatusBadge status={progress.status as TaskRecord['status']} />
        {progress.current_step && (
          <Typography.Text type="secondary">{progress.current_step}</Typography.Text>
        )}
      </div>
      <Progress
        percent={progress.progress}
        status={
          progress.status === 'failed'
            ? 'exception'
            : progress.status === 'completed'
            ? 'success'
            : 'active'
        }
      />
      {progress.error && (
        <Alert type="error" message={progress.error} style={{ marginTop: 8 }} />
      )}
    </div>
  )
}
