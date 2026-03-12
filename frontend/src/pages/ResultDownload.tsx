import { Card, Alert, Button, List, Space, Typography } from 'antd'
import { DownloadOutlined } from '@ant-design/icons'
import { useEffect, useState } from 'react'
import { useProjectStore } from '../store/projectStore'
import { listFiles, downloadUrl } from '../api/files'

export default function ResultDownload() {
  const { currentProject } = useProjectStore()
  const [files, setFiles] = useState<string[]>([])

  useEffect(() => {
    if (!currentProject) return
    listFiles(currentProject.project_id).then(setFiles).catch(console.error)
  }, [currentProject])

  if (!currentProject) {
    return <Alert type="warning" message="请先创建或选择一个项目" />
  }

  const outputFiles = files.filter((f) =>
    f.endsWith('.docx') || f.endsWith('.pptx') || f.endsWith('.json') || f.endsWith('.md')
  )

  return (
    <Card title={`下载成果 — ${currentProject.project_name}`}>
      {outputFiles.length === 0 ? (
        <Typography.Text type="secondary">暂无输出文件，请先执行生成任务</Typography.Text>
      ) : (
        <List
          dataSource={outputFiles}
          renderItem={(filename) => (
            <List.Item>
              <Space>
                <Typography.Text>{filename}</Typography.Text>
                <Button
                  icon={<DownloadOutlined />}
                  size="small"
                  href={downloadUrl(currentProject.project_id, filename)}
                  download={filename}
                >
                  下载
                </Button>
              </Space>
            </List.Item>
          )}
        />
      )}
    </Card>
  )
}
