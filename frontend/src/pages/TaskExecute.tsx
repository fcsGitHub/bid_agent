import { Card, Button, Alert, Space, InputNumber, Typography, message } from 'antd'
import { useState } from 'react'
import { useProjectStore } from '../store/projectStore'
import { triggerGenerate, triggerReview, triggerPpt } from '../api/tasks'
import { useTaskProgress } from '../hooks/useTaskProgress'
import ProgressPanel from '../components/ProgressPanel'

export default function TaskExecute() {
  const { currentProject } = useProjectStore()
  const [activeTaskId, setActiveTaskId] = useState<string | null>(null)
  const [pageLimit, setPageLimit] = useState<number>(20)
  const progress = useTaskProgress(activeTaskId)

  if (!currentProject) {
    return <Alert type="warning" message="请先创建或选择一个项目" />
  }

  const projectId = currentProject.project_id

  const launch = async (fn: () => Promise<string>, label: string) => {
    try {
      const taskId = await fn()
      setActiveTaskId(taskId)
      message.success(`${label}任务已启动，任务ID：${taskId}`)
    } catch {
      message.error(`${label}启动失败`)
    }
  }

  return (
    <Card title={`执行任务 — ${currentProject.project_name}`}>
      <Space direction="vertical" size="large" style={{ width: '100%' }}>
        <div>
          <Typography.Title level={5}>生成投标文档</Typography.Title>
          <Button
            type="primary"
            onClick={() => launch(() => triggerGenerate(projectId), '生成')}
          >
            开始生成
          </Button>
        </div>

        <div>
          <Typography.Title level={5}>审核投标文档</Typography.Title>
          <Button
            onClick={() => launch(() => triggerReview(projectId), '审核')}
          >
            开始审核
          </Button>
        </div>

        <div>
          <Typography.Title level={5}>生成 PPT 汇报</Typography.Title>
          <Space>
            <InputNumber
              min={5}
              max={50}
              value={pageLimit}
              onChange={(v) => setPageLimit(v ?? 20)}
              addonBefore="页数上限"
            />
            <Button
              onClick={() => launch(() => triggerPpt(projectId, { page_limit: pageLimit }), 'PPT')}
            >
              生成 PPT
            </Button>
          </Space>
        </div>

        <ProgressPanel progress={progress} />
      </Space>
    </Card>
  )
}
