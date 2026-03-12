import { Layout, Menu, Typography } from 'antd'
import { FileTextOutlined, FolderOutlined, SettingOutlined } from '@ant-design/icons'
import { Link, useLocation } from 'react-router-dom'
import type { ReactNode } from 'react'

const { Header, Sider, Content } = Layout

const menuItems = [
  { key: '/', icon: <FolderOutlined />, label: <Link to="/">新建项目</Link> },
  { key: '/files', icon: <FileTextOutlined />, label: <Link to="/files">上传文件</Link> },
  { key: '/tasks', icon: <SettingOutlined />, label: <Link to="/tasks">执行任务</Link> },
  { key: '/results', icon: <FileTextOutlined />, label: <Link to="/results">下载成果</Link> },
  { key: '/review', icon: <FileTextOutlined />, label: <Link to="/review">审核报告</Link> },
]

export default function AppLayout({ children }: { children: ReactNode }) {
  const location = useLocation()

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider theme="dark" width={180}>
        <div style={{ padding: '16px', color: '#fff', fontWeight: 'bold', fontSize: 14 }}>
          投标助手
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[location.pathname]}
          items={menuItems}
        />
      </Sider>
      <Layout>
        <Header style={{ background: '#fff', padding: '0 24px' }}>
          <Typography.Title level={4} style={{ margin: '16px 0' }}>
            投标文件生成系统
          </Typography.Title>
        </Header>
        <Content style={{ margin: '24px', background: '#fff', padding: 24, borderRadius: 8 }}>
          {children}
        </Content>
      </Layout>
    </Layout>
  )
}
