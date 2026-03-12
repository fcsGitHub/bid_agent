import { Tag } from 'antd'
import type { TaskRecord } from '../types'

const STATUS_MAP: Record<TaskRecord['status'], { color: string; label: string }> = {
  pending:   { color: 'default',   label: '等待中' },
  running:   { color: 'processing', label: '运行中' },
  completed: { color: 'success',   label: '已完成' },
  failed:    { color: 'error',     label: '失败' },
  cancelled: { color: 'warning',   label: '已取消' },
}

export default function StatusBadge({ status }: { status: TaskRecord['status'] }) {
  const { color, label } = STATUS_MAP[status] ?? { color: 'default', label: status }
  return <Tag color={color}>{label}</Tag>
}
