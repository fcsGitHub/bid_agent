import { Card, Alert, Statistic, Row, Col, Typography } from 'antd'
import { useEffect, useState } from 'react'
import { useProjectStore } from '../store/projectStore'
import { downloadUrl } from '../api/files'
import ReviewIssueTable from '../components/ReviewIssueTable'
import type { ReviewReport as ReviewReportType } from '../types'

export default function ReviewReport() {
  const { currentProject } = useProjectStore()
  const [report, setReport] = useState<ReviewReportType | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!currentProject) return
    const url = downloadUrl(currentProject.project_id, 'outputs/review_report.json')
    fetch(url)
      .then((res) => {
        if (!res.ok) throw new Error('报告文件不存在')
        return res.json() as Promise<ReviewReportType>
      })
      .then(setReport)
      .catch((e: Error) => setError(e.message))
  }, [currentProject])

  if (!currentProject) {
    return <Alert type="warning" message="请先创建或选择一个项目" />
  }

  if (error) {
    return <Alert type="info" message={error} description="请先运行审核任务后再查看报告" />
  }

  if (!report) {
    return <Typography.Text type="secondary">加载中…</Typography.Text>
  }

  return (
    <Card title={`审核报告 — ${currentProject.project_name}`}>
      <Row gutter={16} style={{ marginBottom: 24 }}>
        <Col span={6}>
          <Statistic title="总问题数" value={report.total_issues} />
        </Col>
        <Col span={6}>
          <Statistic title="致命问题" value={report.fatal_count} valueStyle={{ color: '#cf1322' }} />
        </Col>
        <Col span={6}>
          <Statistic title="重要问题" value={report.major_count} valueStyle={{ color: '#d46b08' }} />
        </Col>
        <Col span={6}>
          <Statistic title="轻微问题" value={report.minor_count} valueStyle={{ color: '#1677ff' }} />
        </Col>
      </Row>
      <ReviewIssueTable issues={report.issues} />
    </Card>
  )
}
