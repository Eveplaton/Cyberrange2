import { useEffect, useState } from 'react'
import { App as AntApp, Button, Card, Popconfirm, Space, Tag, Typography } from 'antd'
import { api } from '../api'
import type { ContestItem } from '../types'
import ParticipantManager from './ParticipantManager'

interface BaseTargetInfo { base_target_url: string; docker_network: string }

const statusColor: Record<string, string> = { draft: 'default', running: 'green', paused: 'orange', ended: 'red' }

export default function ContestAdmin({ contest }: { contest: ContestItem }) {
  const { message } = AntApp.useApp()
  const [c, setC] = useState<ContestItem>(contest)
  const [baseTarget, setBaseTarget] = useState<BaseTargetInfo | null>(null)

  useEffect(() => {
    api<BaseTargetInfo>('/health').then((r) => setBaseTarget(r.data)).catch(() => {})
  }, [])

  const patch = async (body: Record<string, unknown>) => {
    await api(`/api/contests/${c.id}`, { method: 'PATCH', body: JSON.stringify(body) })
    message.success('已更新')
    const r = await api<ContestItem>(`/api/contests/${c.id}`)
    setC(r.data)
  }

  const resetAll = async () => {
    await api(`/api/contests/${c.id}/instances/reset`, { method: 'POST' })
    message.success('已批量重置')
  }

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Card size="small" title="赛事操作">
        <Space wrap>
          <Tag color={statusColor[c.status]}>{c.status}</Tag>
          <Tag color={c.team_mode === 'solo' ? 'default' : 'blue'}>{c.team_mode === 'solo' ? '单人赛' : '多人赛'}</Tag>
          {c.status === 'draft' && (
            <Button size="small" type="primary" onClick={() => patch({ status: 'running' })}>开始比赛</Button>
          )}
          {c.status === 'running' && (
            <Button size="small" danger onClick={() => patch({ status: 'paused' })}>暂停比赛</Button>
          )}
          {c.status === 'paused' && (
            <Button size="small" type="primary" onClick={() => patch({ status: 'running' })}>恢复比赛</Button>
          )}
          {(c.status === 'running' || c.status === 'paused') && (
            <Popconfirm title="结束本场比赛？结束后将不能提交" onConfirm={() => patch({ status: 'ended' })}>
              <Button size="small" danger>结束比赛</Button>
            </Popconfirm>
          )}
          {c.is_dark_mode
            ? <Button size="small" onClick={() => patch({ is_dark_mode: 0 })}>解冻榜单</Button>
            : <Button size="small" onClick={() => patch({ is_dark_mode: 1 })}>冻结榜单</Button>}
          <Popconfirm title="批量重置本场动态靶标？" onConfirm={resetAll}>
            <Button size="small">批量重置靶标</Button>
          </Popconfirm>
          <a href={`/api/contests/${c.id}/export/scoreboard`}><Button size="small">导出成绩</Button></a>
          <a href={`/api/contests/${c.id}/export/submissions`}><Button size="small">导出答题日志</Button></a>
          <a href={`/api/contests/${c.id}/export/writeups`}><Button size="small">导出WriteUp</Button></a>
        </Space>
        {baseTarget && (
          <div style={{ marginTop: 10 }}>
            <Typography.Text type="secondary">基础靶标通道：</Typography.Text>
            <a href={baseTarget.base_target_url} target="_blank" rel="noreferrer">{baseTarget.base_target_url}</a>
            <Tag style={{ marginLeft: 8 }}>{baseTarget.docker_network}</Tag>
          </div>
        )}
      </Card>
      <ParticipantManager contestId={c.id} />
    </Space>
  )
}
