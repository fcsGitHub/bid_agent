import { Table, Tag } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import type { ReviewIssue } from '../types'

const SEVERITY_COLOR: Record<ReviewIssue['severity'], string> = {
  fatal: 'red',
  major: 'orange',
  minor: 'blue',
}

const columns: ColumnsType<ReviewIssue> = [
  {
    title: '严重程度',
    dataIndex: 'severity',
    width: 90,
    render: (v: ReviewIssue['severity']) => (
      <Tag color={SEVERITY_COLOR[v]}>{v.toUpperCase()}</Tag>
    ),
    filters: [
      { text: 'Fatal', value: 'fatal' },
      { text: 'Major', value: 'major' },
      { text: 'Minor', value: 'minor' },
    ],
    onFilter: (value, record) => record.severity === value,
  },
  { title: '检查器', dataIndex: 'checker', width: 110 },
  { title: '章节', dataIndex: 'section_id', width: 100 },
  { title: '问题描述', dataIndex: 'description', ellipsis: true },
  { title: '改进建议', dataIndex: 'suggestion', ellipsis: true },
]

interface Props {
  issues: ReviewIssue[]
}

export default function ReviewIssueTable({ issues }: Props) {
  return (
    <Table<ReviewIssue>
      rowKey="issue_id"
      columns={columns}
      dataSource={issues}
      size="small"
      pagination={{ pageSize: 20 }}
    />
  )
}
