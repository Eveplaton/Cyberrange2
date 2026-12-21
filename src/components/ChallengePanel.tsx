import { useCallback, useEffect, useState } from 'react'
import { App as AntApp, Button, Card, Descriptions, Drawer, Empty, Input, List, Popconfirm, Space, Tag, Typography, Upload } from 'antd'
import { CheckCircleFilled, PlayCircleOutlined, ReloadOutlined, StopOutlined, UploadOutlined } from '@ant-design/icons'
import { api, upload } from '../api'
import { CATEGORY_COLOR, DIFFICULTY_COLOR, type ChallengeDetail, type ChallengeItem, type InstanceInfo } from '../types'

export default function ChallengePanel({ contestId, manager = false, onChanged }: { contestId: number; manager?: boolean; onChanged?: () => void }) {
  const { message } = AntApp.useApp()
  const [challenges, setChallenges] = useState<ChallengeItem[]>([])
  const [active, setActive] = useState<ChallengeDetail | null>(null)
  const [flag, setFlag] = useState('')
  const [instance, setInstance] = useState<InstanceInfo | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const load = useCallback(() => {
    api<ChallengeItem[]>(`/api/contests/${contestId}/challenges`).then((r) => setChallenges(r.data)).catch(() => {})
  }, [contestId])

  useEffect(() => { load() }, [load])

  const loadInstance = useCallback(async (cid: number) => {
    try {
      const r = await api<InstanceInfo | null>(`/api/contests/${contestId}/challenges/${cid}/instance`)
      setInstance(r.data)
    } catch { setInstance(null) }
  }, [contestId])

  const open = async (c: ChallengeItem) => {
    try {
      const r = await api<ChallengeDetail>(`/api/contests/${contestId}/challenges/${c.id}`)
      setActive(r.data)
      setFlag('')
      if (c.is_dynamic) await loadInstance(c.id)
      else setInstance(null)
    } catch { /* 无权查看时忽略 */ }
  }

  const submit = async () => {
    if (!active || !flag.trim()) return
    setSubmitting(true)
    try {
      const r = await api<{ verdict: string; points?: number; bonus?: number }>(
        `/api/contests/${contestId}/challenges/${active.id}/submit`,
        { method: 'POST', body: JSON.stringify({ flag }) })
      const d = r.data
      if (d.verdict === 'correct') {
        message.success(`回答正确！+${d.points ?? 0} 分${d.bonus ? `（血奖 +${d.bonus}）` : ''}`)
        load()
      } else if (d.verdict === 'incorrect') message.error('答案错误')
      else if (d.verdict === 'already_solved') message.info('该题已解出')
      else if (d.verdict === 'no_instance') message.warning('请先启动实例')
    } finally { setSubmitting(false) }
  }

  const startInstance = async () => {
    if (!active) return
    const r = await api<InstanceInfo>(`/api/contests/${contestId}/challenges/${active.id}/instances`, { method: 'POST' })
    setInstance(r.data)
    message.success('实例已启动')
  }

  const stopInstance = async () => {
    if (!active) return
    await api(`/api/contests/${contestId}/challenges/${active.id}/instance`, { method: 'DELETE' })
    setInstance(null)
    message.success('实例已停止')
  }

  const resetInstance = async () => {
    if (!active) return
    const r = await api<InstanceInfo>(`/api/contests/${contestId}/challenges/${active.id}/instance/reset`, { method: 'POST' })
    setInstance(r.data)
    message.success('实例已重置，flag 已重新签发')
  }

  const togglePublish = async (c: ChallengeItem) => {
    await api(`/api/contests/${contestId}/challenges/${c.id}`, { method: 'PATCH', body: JSON.stringify({ is_published: c.is_published ? 0 : 1 }) })
    message.success(c.is_published ? '已下架' : '已发布')
    load(); onChanged?.()
  }

  const deleteChallenge = async (c: ChallengeItem) => {
    await api(`/api/contests/${contestId}/challenges/${c.id}`, { method: 'DELETE' })
    message.success('已删除')
    load(); onChanged?.()
  }

  const doUpload = async (file: File) => {
    if (!active) return
    await upload(`/api/contests/${contestId}/challenges/${active.id}/attachments`, file)
    message.success('附件已上传')
    const r = await api<ChallengeDetail>(`/api/contests/${contestId}/challenges/${active.id}`)
    setActive(r.data)
    load()
  }

  return (
    <div>
      <List
        grid={{ gutter: 16, xs: 1, sm: 2, md: 3 }}
        dataSource={challenges}
        locale={{ emptyText: <Empty description="暂无题目" /> }}
        renderItem={(c) => (
          <List.Item>
            <Card
              hoverable
              onClick={() => open(c)}
              title={c.title}
              extra={c.solved ? <CheckCircleFilled style={{ color: '#16a34a' }} /> : null}
              actions={manager ? [
                <Button key="pub" type="link" size="small" onClick={(e) => { e.stopPropagation(); togglePublish(c) }}>
                  {c.is_published ? '下架' : '发布'}
                </Button>,
                <Popconfirm key="del" title="删除该题？" onConfirm={() => deleteChallenge(c)}>
                  <Button type="link" size="small" danger onClick={(e) => e.stopPropagation()}>删除</Button>
                </Popconfirm>,
              ] : undefined}
            >
              <Space wrap size={4}>
                {c.category && <Tag color={CATEGORY_COLOR[c.category]}>{c.category}</Tag>}
                {c.difficulty && <Tag color={DIFFICULTY_COLOR[c.difficulty]}>{c.difficulty}</Tag>}
                {c.is_dynamic ? <Tag>动态</Tag> : null}
                {!c.is_published && <Tag color="orange">草稿</Tag>}
              </Space>
              <div style={{ marginTop: 8 }}>
                <Typography.Text type="secondary">{c.score} 分</Typography.Text>
              </div>
            </Card>
          </List.Item>
        )}
      />

      <Drawer
        width={560}
        open={!!active}
        onClose={() => setActive(null)}
        title={active?.title}
      >
        {active && (
          <Space direction="vertical" size={16} style={{ width: '100%' }}>
            <Space wrap size={4}>
              {active.category && <Tag color={CATEGORY_COLOR[active.category]}>{active.category}</Tag>}
              {active.difficulty && <Tag color={DIFFICULTY_COLOR[active.difficulty]}>{active.difficulty}</Tag>}
              <Tag color="blue">{active.score} 分</Tag>
              {active.is_dynamic ? <Tag>动态靶标</Tag> : null}
            </Space>

            <Descriptions column={1} size="small" bordered>
              <Descriptions.Item label="题目描述">{active.description || '（无描述）'}</Descriptions.Item>
              {(active.attachments.length > 0 || manager) && (
                <Descriptions.Item label="附件">
                  <Space direction="vertical" style={{ width: '100%' }}>
                    {active.attachments.map((a) => (
                      <a key={a.id} href={`/api/contests/${contestId}/attachments/${a.id}/download`} target="_blank" rel="noreferrer">
                        {a.file_name}
                      </a>
                    ))}
                    {manager && (
                      <Upload showUploadList={false} beforeUpload={(f) => { doUpload(f); return false }}>
                        <Button size="small" icon={<UploadOutlined />}>上传附件</Button>
                      </Upload>
                    )}
                  </Space>
                </Descriptions.Item>
              )}
            </Descriptions>

            {active.is_dynamic ? (
              <Card size="small" title="靶标实例">
                {instance ? (
                  <Space direction="vertical" style={{ width: '100%' }}>
                    <Typography.Text>状态：<Tag color="green">{instance.status}</Tag></Typography.Text>
                    <Space>
                      <Typography.Text copyable className="mono">{instance.access_url}</Typography.Text>
                      <a href={instance.access_url} target="_blank" rel="noreferrer">打开</a>
                    </Space>
                    <Space>
                      <Button icon={<ReloadOutlined />} onClick={resetInstance}>重置</Button>
                      <Button danger icon={<StopOutlined />} onClick={stopInstance}>停止</Button>
                    </Space>
                  </Space>
                ) : (
                  <Button type="primary" icon={<PlayCircleOutlined />} onClick={startInstance}>启动实例</Button>
                )}
              </Card>
            ) : null}

            <Card size="small" title="提交 Flag">
              <Space.Compact style={{ width: '100%' }}>
                <Input
                  className="mono"
                  placeholder="flag{...}"
                  value={flag}
                  onChange={(e) => setFlag(e.target.value)}
                  onPressEnter={submit}
                />
                <Button type="primary" loading={submitting} onClick={submit}>提交</Button>
              </Space.Compact>
            </Card>
          </Space>
        )}
      </Drawer>
    </div>
  )
}
