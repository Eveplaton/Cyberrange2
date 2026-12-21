import { useNavigate } from 'react-router-dom'
import { Button, Space } from 'antd'
import { ArrowRightOutlined, SafetyCertificateOutlined } from '@ant-design/icons'
import { useAuth } from '../auth-context'

const btnStyle = { height: 54, padding: '0 36px', fontSize: 18 }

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
        textAlign: 'center',
        padding: '15vh 24px 48px',
        background: 'linear-gradient(135deg,#0f172a 0%,#1e3a8a 60%,#0e7490 100%)',
      }}
    >
      <SafetyCertificateOutlined style={{ fontSize: 'clamp(72px, 8vw, 100px)', color: '#38bdf8' }} />
      <h1
        style={{
          color: '#fff',
          fontSize: 'clamp(36px, 5.5vw, 60px)',
          fontWeight: 800,
          letterSpacing: 2,
          margin: '24px 0 40px',
        }}
      >
        网络靶场 · CTF 平台
      </h1>
      <Space size={20}>
        {user ? (
          <>
            <Button type="primary" size="large" icon={<ArrowRightOutlined />} style={btnStyle} onClick={() => nav('/contests')}>进入赛事</Button>
            <Button size="large" style={btnStyle} onClick={() => nav('/contests')}>赛事列表</Button>
          </>
        ) : (
          <>
            <Button type="primary" size="large" style={btnStyle} onClick={() => nav('/login')}>登录</Button>
            <Button size="large" style={btnStyle} onClick={() => nav('/login?mode=register')}>注册账号</Button>
          </>
        )}
      </Space>
    </div>
  )
}
