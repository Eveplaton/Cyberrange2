import { useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { Alert, Button, Card, Form, Input, Typography } from 'antd'
import { App as AntApp } from 'antd'
import { api } from '../api'
import { useAuth } from '../auth-context'

const { Title } = Typography

export default function Login() {
  const { login } = useAuth()
  const nav = useNavigate()
  const [params] = useSearchParams()
  const { message } = AntApp.useApp()
  const [mode, setMode] = useState<'login' | 'register'>(params.get('mode') === 'register' ? 'register' : 'login')
  const [form] = Form.useForm()

  const onFinish = async (values: { username: string; password: string; password2?: string }) => {
    try {
      if (mode === 'register') {
        if (values.password !== values.password2) {
          message.warning('两次输入的密码不一致')
          return
        }
        const r = await api('/api/auth/register', { method: 'POST', body: JSON.stringify({ username: values.username, password: values.password }) })
        if (r.code === 1001) {
          message.warning('用户名已存在')
          return
        }
        message.success('注册成功，请登录')
        setMode('login')
        form.resetFields()
        return
      }
      await login(values.username, values.password)
      nav('/contests')
    } catch {
      /* 错误提示已在 api 层弹出 */
    }
  }

  return (
    <div className="page-wrap" style={{ maxWidth: 420 }}>
      <Card>
        <Title level={4} style={{ textAlign: 'center' }}>{mode === 'login' ? '登录' : '注册账号'}</Title>
        {mode === 'login' && (
          <Alert type="info" showIcon style={{ marginBottom: 16 }}
            message="演示账号：admin / admin12345（管理员）、player_A / player123（A 队）" />
        )}
        <Form form={form} layout="vertical" onFinish={onFinish}>
          <Form.Item name="username" label="用户名" rules={[{ required: true, message: '请输入用户名' }]}>
            <Input autoFocus placeholder="用户名" />
          </Form.Item>
          <Form.Item name="password" label="密码" rules={[{ required: true, message: '请输入密码' }]}>
            <Input.Password placeholder="密码" />
          </Form.Item>
          {mode === 'register' && (
            <Form.Item name="password2" label="确认密码" rules={[{ required: true, message: '请再次输入密码' }]}>
              <Input.Password placeholder="再次输入密码" />
            </Form.Item>
          )}
          <Button type="primary" htmlType="submit" block>{mode === 'login' ? '登录' : '注册'}</Button>
        </Form>
        <div style={{ textAlign: 'center', marginTop: 12 }}>
          <Button type="link" onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); form.resetFields() }}>
            {mode === 'login' ? '没有账号？注册' : '已有账号？登录'}
          </Button>
        </div>
      </Card>
    </div>
  )
}
