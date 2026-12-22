import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { App as AntApp, Button, Card, Col, DatePicker, Form, Input, InputNumber, Modal, Popconfirm, Row, Select, Space, Tag, Typography } from 'antd'
import dayjs from 'dayjs'
import { api } from '../api'
import { hasPerm, useAuth } from '../auth-context'
import type { ContestItem } from '../types'

export default function ContestList() {
  const { message } = AntApp.useApp()
  const { user } = useAuth()
  const nav = useNavigate()
  const [list, setList] = useState<ContestItem[]>([])
  const [modal, setModal] = useState(false)
  const [creating, setCreating] = useState(false)
  const [form] = Form.useForm()
  const teamMode = Form.useWatch('team_mode', form)

  const load = () => api<ContestItem[]>('/api/contests').then((r) => setList(r.data)).catch(() => {})
  useEffect(() => { load() }, [])

  const create = async (values: { title: string; range?: [dayjs.Dayjs, dayjs.Dayjs]; team_mode: string; team_size?: number }) => {
    setCreating(true)
    try {
      await api('/api/contests', {
        method: 'POST',
        body: JSON.stringify({
          title: values.title,
          start_at: values.range ? Math.floor(values.range[0].valueOf() / 1000) : null,
          end_at: values.range ? Math.floor(values.range[1].valueOf() / 1000) : null,
          team_mode: values.team_mode,
          team_size: values.team_size ?? 3,
        }),
      })
      message.success('创建成功')
      setModal(false)
      form.resetFields()
      load()
    } finally { setCreating(false) }
  }

  const register = async (id: number) => {
    await api(`/api/contests/${id}/register`, { method: 'POST' })
    message.success('报名成功')
    load()
  }

  const remove = async (id: number) => {
    await api(`/api/contests/${id}`, { method: 'DELETE' })
    message.success('已删除')
    load()
  }

  const statusColor: Record<string, string> = { draft: 'default', running: 'green', paused: 'orange', ended: 'red' }

  return (
    <div className="page-wrap">
      <Space style={{ width: '100%', justifyContent: 'space-between', marginBottom: 16 }}>
        <Typography.Title level={4} style={{ margin: 0 }}>赛事</Typography.Title>
        {hasPerm(user, 'contest:manage') && <Button type="primary" onClick={() => setModal(true)}>创建比赛</Button>}
      </Space>
      <Row gutter={[16, 16]}>
        {list.map((c) => {
          const actions: React.ReactNode[] = []
          if (c.registered) {
            actions.push(<Button key="play" type="link" onClick={() => nav(`/contests/${c.id}/play`)}>进入参赛区</Button>)
          } else {
            actions.push(<Button key="reg" type="link" onClick={() => register(c.id)}>报名参赛</Button>)
          }
          actions.push(<Button key="detail" type="link" onClick={() => nav(`/contests/${c.id}`)}>详情</Button>)
          if (c.can_manage && hasPerm(user, 'contest:manage')) {
            actions.push(
              <Popconfirm key="del" title="删除本场赛事？" onConfirm={() => remove(c.id)}>
                <Button type="link" danger>删除</Button>
              </Popconfirm>,
            )
          }
          return (
            <Col xs={24} sm={12} lg={8} key={c.id}>
              <Card title={c.title} extra={<Tag color={statusColor[c.status]}>{c.status}</Tag>} actions={actions}>
                <Typography.Text type="secondary">
                  {c.start_at ? dayjs(c.start_at * 1000).format('MM-DD HH:mm') : '—'}
                  {' ~ '}
                  {c.end_at ? dayjs(c.end_at * 1000).format('MM-DD HH:mm') : '—'}
                </Typography.Text>
                <div style={{ marginTop: 8 }}>
                  <Tag color={c.team_mode === 'solo' ? 'default' : 'blue'}>{c.team_mode === 'solo' ? '单人赛' : '多人赛'}</Tag>
                  {c.team_name && <Tag>队伍：{c.team_name}</Tag>}
                  {c.participant_status === 'banned' && <Tag color="red">本场已停用</Tag>}
                  {c.can_manage && <Tag color="blue">本场管理员</Tag>}
                </div>
              </Card>
            </Col>
          )
        })}
      </Row>
      <Modal open={modal} title="创建比赛" onCancel={() => setModal(false)} onOk={() => form.submit()}
        confirmLoading={creating} okText="创建">
        <Form form={form} layout="vertical" onFinish={create}>
          <Form.Item name="title" label="标题" rules={[{ required: true, message: '请输入标题' }]}>
            <Input placeholder="比赛标题" />
          </Form.Item>
          <Form.Item name="team_mode" label="赛制" initialValue="team">
            <Select options={[
              { value: 'solo', label: '单人赛（独立参赛，不可组队）' },
              { value: 'team', label: '多人赛（可邀请组队）' },
            ]} />
          </Form.Item>
          {teamMode !== 'solo' && (
            <Form.Item name="team_size" label="队伍人数上限（n）" initialValue={3}
              extra="队长点击生成邀请码时，一次生成 n-1 个唯一邀请码">
              <InputNumber min={2} max={20} style={{ width: '100%' }} />
            </Form.Item>
          )}
          <Form.Item name="range" label="起止时间（可选）">
            <DatePicker.RangePicker showTime style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  )
}
