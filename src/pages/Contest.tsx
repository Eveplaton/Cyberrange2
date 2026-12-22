import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { App as AntApp, Button, Card, Descriptions, Form, Input, InputNumber, List, Modal, Select, Space, Tabs, Tag, Typography } from 'antd'
import dayjs from 'dayjs'
import { api } from '../api'
import type { AnnouncementItem, ContestItem } from '../types'
import ChallengePanel from '../components/ChallengePanel'
import Scoreboard from '../components/Scoreboard'
import TeamPanel from '../components/TeamPanel'

export default function Contest() {
  const { id } = useParams()
  const cid = Number(id)
  const { message } = AntApp.useApp()
  const [contest, setContest] = useState<ContestItem | null>(null)
  const [announcements, setAnnouncements] = useState<AnnouncementItem[]>([])
  const [annModal, setAnnModal] = useState(false)
  const [chModal, setChModal] = useState(false)
  const [annForm] = Form.useForm()
  const [chForm] = Form.useForm()
  const isDynamic = Form.useWatch('is_dynamic', chForm)

  const loadContest = () => api<ContestItem>(`/api/contests/${cid}`).then((r) => setContest(r.data)).catch(() => {})
  const loadAnn = () => api<AnnouncementItem[]>(`/api/contests/${cid}/announcements`).then((r) => setAnnouncements(r.data)).catch(() => {})
  useEffect(() => { loadContest(); loadAnn() }, [cid])

  const createAnn = async (values: { title: string; content?: string }) => {
    await api(`/api/contests/${cid}/announcements`, { method: 'POST', body: JSON.stringify(values) })
    message.success('发布成功'); setAnnModal(false); annForm.resetFields(); loadAnn()
  }

  const createChallenge = async (values: Record<string, unknown>) => {
    const payload: Record<string, unknown> = { ...values, is_dynamic: values.is_dynamic ? 1 : 0 }
    if (payload.is_dynamic === 1) delete payload.static_flag
    await api(`/api/contests/${cid}/challenges`, { method: 'POST', body: JSON.stringify(payload) })
    message.success('题目已创建（草稿）'); setChModal(false); chForm.resetFields()
  }

  const manager = !!contest?.can_manage
  const statusColor: Record<string, string> = { draft: 'default', running: 'green', paused: 'orange', ended: 'red' }

  return (
    <div className="page-wrap">
      <Space style={{ marginBottom: 12 }}>
        <Typography.Title level={4} style={{ margin: 0 }}>{contest?.title}</Typography.Title>
        {contest && <Tag color={statusColor[contest.status]}>{contest.status}</Tag>}
        {manager && <Tag color="blue">本场管理员</Tag>}
      </Space>
      <Tabs
        items={[
          {
            key: 'overview', label: '概览',
            children: (
              <Space direction="vertical" size={16} style={{ width: '100%' }}>
                <Card size="small">
                  <Descriptions column={2} size="small">
                    <Descriptions.Item label="开始时间">{contest?.start_at ? dayjs(contest.start_at * 1000).format('YYYY-MM-DD HH:mm') : '—'}</Descriptions.Item>
                    <Descriptions.Item label="结束时间">{contest?.end_at ? dayjs(contest.end_at * 1000).format('YYYY-MM-DD HH:mm') : '—'}</Descriptions.Item>
                  </Descriptions>
                </Card>
                <TeamPanel contestId={cid} teamMode={contest?.team_mode} teamSize={contest?.team_size} onChanged={loadContest} />
              </Space>
            ),
          },
          {
            key: 'challenges', label: '题目',
            children: (
              <Space direction="vertical" size={16} style={{ width: '100%' }}>
                {manager && <Button type="primary" onClick={() => setChModal(true)}>新建题目</Button>}
                <ChallengePanel contestId={cid} manager={manager} onChanged={loadContest} />
              </Space>
            ),
          },
          { key: 'scoreboard', label: '排行榜', children: <Scoreboard contestId={cid} /> },
          {
            key: 'announcements', label: '公告',
            children: (
              <Space direction="vertical" size={12} style={{ width: '100%' }}>
                {manager && <Button onClick={() => setAnnModal(true)}>发布公告</Button>}
                <List
                  bordered
                  dataSource={announcements}
                  renderItem={(a) => (
                    <List.Item>
                      <List.Item.Meta
                        title={a.title}
                        description={<span>{a.content}<div style={{ marginTop: 4 }}><Typography.Text type="secondary" style={{ fontSize: 12 }}>{dayjs(a.created_at * 1000).format('YYYY-MM-DD HH:mm')}</Typography.Text></div></span>}
                      />
                    </List.Item>
                  )}
                />
              </Space>
            ),
          },
        ]}
      />

      <Modal open={annModal} title="发布公告" onCancel={() => setAnnModal(false)} onOk={() => annForm.submit()} okText="发布">
        <Form form={annForm} layout="vertical" onFinish={createAnn}>
          <Form.Item name="title" label="标题" rules={[{ required: true, message: '请输入标题' }]}><Input /></Form.Item>
          <Form.Item name="content" label="内容"><Input.TextArea rows={3} /></Form.Item>
        </Form>
      </Modal>

      <Modal open={chModal} title="新建题目" onCancel={() => setChModal(false)} onOk={() => chForm.submit()} okText="创建" width={560}>
        <Form form={chForm} layout="vertical" onFinish={createChallenge} initialValues={{
          category: 'web', difficulty: 'easy', low_rate: 0.1, flag_check_mode: 'EXACT',
          is_dynamic: 0, docker_image: 'cyberrange/web-signin:latest', flag_env_name: 'FLAG', container_port: 80,
        }}>
          <Form.Item name="title" label="标题" rules={[{ required: true, message: '请输入标题' }]}><Input /></Form.Item>
          <Form.Item name="is_dynamic" label="题目类型">
            <Select options={[
              { value: 0, label: '静态题（固定 Flag）' },
              { value: 1, label: '动态题（每队独立实例与 Flag）' },
            ]} />
          </Form.Item>
          <Space size={12} style={{ display: 'flex' }}>
            <Form.Item name="category" label="分类" style={{ width: 160 }}>
              <Select options={[
                { value: 'web', label: 'Web' },
                { value: 'pwn', label: 'Pwn' },
                { value: 'reverse', label: 'Reverse' },
                { value: 'crypto', label: 'Crypto' },
                { value: 'misc', label: 'Misc' },
                { value: 'forensics', label: '流量分析' },
              ]} />
            </Form.Item>
            <Form.Item name="difficulty" label="难度" style={{ width: 160 }}>
              <Select options={['easy', 'medium', 'hard', 'insane'].map((v) => ({ value: v, label: v }))} />
            </Form.Item>
          </Space>
          <Space size={12} style={{ display: 'flex' }}>
            <Form.Item name="initial_score" label="初始分值" rules={[{ required: true }]} style={{ width: 160 }}>
              <InputNumber min={1} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="decay_step" label="衰减步长" style={{ width: 160 }}>
              <InputNumber min={0} style={{ width: '100%' }} />
            </Form.Item>
          </Space>
          {isDynamic === 1 ? (
            <>
              <Form.Item name="docker_image" label="镜像（docker image:tag）" rules={[{ required: true, message: '请输入镜像' }]}>
                <Input className="mono" placeholder="cyberrange/web-signin:latest" />
              </Form.Item>
              <Space size={12} style={{ display: 'flex' }}>
                <Form.Item name="flag_env_name" label="Flag 环境变量" style={{ width: 220 }}>
                  <Input className="mono" placeholder="FLAG" />
                </Form.Item>
                <Form.Item name="container_port" label="容器端口" style={{ width: 160 }}>
                  <InputNumber min={1} max={65535} style={{ width: '100%' }} />
                </Form.Item>
              </Space>
            </>
          ) : (
            <Form.Item name="static_flag" label="Flag" rules={[{ required: true, message: '请输入 flag' }]}>
              <Input className="mono" placeholder="flag{...}" />
            </Form.Item>
          )}
          <Form.Item name="description" label="题目描述"><Input.TextArea rows={3} /></Form.Item>
        </Form>
      </Modal>
    </div>
  )
}
