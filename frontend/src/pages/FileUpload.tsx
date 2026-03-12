import { Card, Alert, Space, Typography, Divider } from 'antd'
import { useProjectStore } from '../store/projectStore'
import FileUploader from '../components/FileUploader'

export default function FileUpload() {
  const { currentProject } = useProjectStore()

  if (!currentProject) {
    return <Alert type="warning" message="请先创建或选择一个项目" />
  }

  const projectId = currentProject.project_id

  return (
    <Card title={`上传文件 — ${currentProject.project_name}`}>
      <Space direction="vertical" size="large" style={{ width: '100%' }}>
        <div>
          <Typography.Text strong>投标模板 (.docx)</Typography.Text>
          <div style={{ marginTop: 8 }}>
            <FileUploader projectId={projectId} fileType="template" accept=".docx" label="选择模板" />
          </div>
        </div>

        <Divider />

        <div>
          <Typography.Text strong>大纲文件 (.json)</Typography.Text>
          <div style={{ marginTop: 8 }}>
            <FileUploader projectId={projectId} fileType="outline" accept=".json" label="选择大纲" />
          </div>
        </div>

        <Divider />

        <div>
          <Typography.Text strong>知识库文件 (.txt / .md / .pdf)</Typography.Text>
          <div style={{ marginTop: 8 }}>
            <FileUploader projectId={projectId} fileType="knowledge" accept=".txt,.md,.pdf" label="选择知识库文件" />
          </div>
        </div>

        <Divider />

        <div>
          <Typography.Text strong>PPT 模板 (.pptx)</Typography.Text>
          <div style={{ marginTop: 8 }}>
            <FileUploader projectId={projectId} fileType="ppt_template" accept=".pptx" label="选择PPT模板" />
          </div>
        </div>

        <Divider />

        <div>
          <Typography.Text strong>审核规则 (.md)</Typography.Text>
          <div style={{ marginTop: 8 }}>
            <FileUploader projectId={projectId} fileType="review_rules" accept=".md" label="选择审核规则" />
          </div>
        </div>
      </Space>
    </Card>
  )
}
