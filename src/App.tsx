import { Link, Route, Routes, useNavigate } from 'react-router-dom'
import { Button, Dropdown, Layout, Space } from 'antd'
import { LogoutOutlined, SafetyCertificateOutlined, UserOutlined } from '@ant-design/icons'
import { canManageAnyContest, hasPerm, useAuth } from './auth-context'
import Home from './pages/Home'
import Login from './pages/auth'
import ContestList from './pages/ContestList'
import Contest from './pages/Contest'
import Play from './pages/Play'
import Admin from './pages/Admin'
import ContestManage from './pages/ContestManage'

const { Header, Content } = Layout

function Shell() {
  const { user, logout } = useAuth()
  const nav = useNavigate()

  const showAdmin = hasPerm(user, 'user:manage', 'role:manage', 'audit:view', 'contest:manage')
  const showManage = canManageAnyContest(user)

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Header style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', background: '#0f172a', paddingInline: 24 }}>
        <Space size={20} align="center">
          <Link to="/" style={{ color: '#fff', fontWeight: 700, fontSize: 17, display: 'flex', alignItems: 'center', gap: 8 }}>
            <SafetyCertificateOutlined style={{ color: '#38bdf8' }} /> 网络靶场
          </Link>
          {user && (
            <Space size={8}>
              <Button type="text" style={{ color: '#e2e8f0' }} onClick={() => nav('/contests')}>赛事</Button>
              {showManage && <Button type="text" style={{ color: '#e2e8f0' }} onClick={() => nav('/manage')}>赛事管理</Button>}
              {showAdmin && <Button type="text" style={{ color: '#e2e8f0' }} onClick={() => nav('/admin')}>后台</Button>}
            </Space>
          )}
        </Space>
        {user ? (
          <Dropdown
            menu={{
              items: [
                { key: 'logout', icon: <LogoutOutlined />, label: '退出登录', onClick: () => { logout(); nav('/') } },
              ],
            }}
          >
            <Button type="text" icon={<UserOutlined />} style={{ color: '#e2e8f0' }}>{user.username}</Button>
          </Dropdown>
        ) : (
          <Button onClick={() => nav('/login')}>登录</Button>
        )}
      </Header>
      <Content>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/login" element={<Login />} />
          <Route path="/contests" element={<ContestList />} />
          <Route path="/contests/:id" element={<Contest />} />
          <Route path="/contests/:id/play" element={<Play />} />
          <Route path="/manage" element={<ContestManage />} />
          <Route path="/admin" element={<Admin />} />
        </Routes>
      </Content>
    </Layout>
  )
}

export default Shell
