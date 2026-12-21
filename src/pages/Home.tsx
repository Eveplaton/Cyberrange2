import { useNavigate } from 'react-router-dom'
import { Button, Space, Typography } from 'antd'
import { ArrowRightOutlined, SafetyCertificateOutlined } from '@ant-design/icons'
import { useAuth } from '../auth-context'

const { Title } = Typography

export default function Home() {
  const { user } = useAuth()
  const nav = useNavigate()

  return (
    <div
      style={{
        minHeight: 'calc(100vh - 64px)',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        textAlign: 'center',
        padding: '48px 24px',
        background: 'linear-gradient(135deg,#0f172a 0%,#1e3a8a 60%,#0e7490 100%)',
      }}
    >
      <SafetyCertificateOutlined style={{ fontSize: 56, color: '#38bdf8' }} />
      <Title level={2} style={{ color: '#fff', marginTop: 16, marginBottom: 28 }}>
        网络靶场 · CTF 平台
      </Title>
      <Space size={12}>
        {user ? (
          <>
            <Button type="primary" size="large" icon={<ArrowRightOutlined />} onClick={() => nav('/contests')}>进入赛事</Button>
            <Button size="large" onClick={() => nav('/contests')}>赛事列表</Button>
          </>
        ) : (
          <>
            <Button type="primary" size="large" onClick={() => nav('/login')}>登录</Button>
            <Button size="large" onClick={() => nav('/login?mode=register')}>注册账号</Button>
          </>
        )}
      </Space>
    </div>
  )
}
