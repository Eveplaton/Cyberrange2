import { useNavigate } from 'react-router-dom'
import { Button, Card, Space, Typography } from 'antd'
import { ArrowRightOutlined, SafetyCertificateOutlined } from '@ant-design/icons'
import { useAuth } from '../auth-context'

const { Title, Paragraph } = Typography

export default function Home() {
  const { user } = useAuth()
  const nav = useNavigate()

  return (
    <div className="page-wrap">
      <Card style={{ textAlign: 'center', padding: '48px 24px', background: 'linear-gradient(135deg,#0f172a,#1e3a8a 60%,#0e7490)' }}>
        <SafetyCertificateOutlined style={{ fontSize: 48, color: '#38bdf8' }} />
        <Title level={2} style={{ color: '#fff', marginTop: 16 }}>网络靶场 · CTF 平台</Title>
        <Paragraph style={{ color: '#e2e8f0', fontSize: 16 }}>
          报名赛事、组建队伍、解题提交 Flag、实时排行榜，一个完整的 CTF 闭环。
        </Paragraph>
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
      </Card>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: 16, marginTop: 24 }}>
        <Card title="做题模块"><Paragraph type="secondary">静态 / 动态题、附件下载、提交判题、动态分与血奖。</Paragraph></Card>
        <Card title="组队协作"><Paragraph type="secondary">队长建队、邀请码加入、队长/队员角色。</Paragraph></Card>
        <Card title="访问控制"><Paragraph type="secondary">RBAC 权限 + 跨队伍资源隔离，越权统一 403 并落审计。</Paragraph></Card>
      </div>
    </div>
  )
}
