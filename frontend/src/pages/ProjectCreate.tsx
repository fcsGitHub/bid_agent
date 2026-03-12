import { Form, Input, Select, Button, Card, message } from 'antd'
import { useNavigate } from 'react-router-dom'
import { createProject } from '../api/projects'
import { useProjectStore } from '../store/projectStore'

interface FormValues {
  project_name: string
  bidder_name: string
  tender_org: string
  project_type: string
  budget?: string
  deadline?: string
  requirements?: string
}

export default function ProjectCreate() {
  const [form] = Form.useForm<FormValues>()
  const navigate = useNavigate()
  const { setCurrentProject, addProject } = useProjectStore()

  const onFinish = async (values: FormValues) => {
    try {
      const project = await createProject(values)
      addProject(project)
      setCurrentProject(project)
      message.success('项目创建成功')
      navigate('/files')
    } catch {
      message.error('创建失败，请重试')
    }
  }

  return (
    <Card title="新建投标项目">
      <Form form={form} layout="vertical" onFinish={onFinish} style={{ maxWidth: 600 }}>
        <Form.Item name="project_name" label="项目名称" rules={[{ required: true }]}>
          <Input placeholder="智慧园区建设项目" />
        </Form.Item>
        <Form.Item name="bidder_name" label="投标单位" rules={[{ required: true }]}>
          <Input placeholder="科技公司" />
        </Form.Item>
        <Form.Item name="tender_org" label="招标单位" rules={[{ required: true }]}>
          <Input placeholder="某市政府" />
        </Form.Item>
        <Form.Item name="project_type" label="项目类型" rules={[{ required: true }]}>
          <Select
            options={[
              { value: '服务类', label: '服务类' },
              { value: '工程类', label: '工程类' },
              { value: '货物类', label: '货物类' },
            ]}
          />
        </Form.Item>
        <Form.Item name="budget" label="预算金额">
          <Input placeholder="500万元" />
        </Form.Item>
        <Form.Item name="deadline" label="截标日期">
          <Input placeholder="2026-06-01" />
        </Form.Item>
        <Form.Item name="requirements" label="特殊要求">
          <Input.TextArea rows={3} />
        </Form.Item>
        <Form.Item>
          <Button type="primary" htmlType="submit">
            创建项目
          </Button>
        </Form.Item>
      </Form>
    </Card>
  )
}
