import { useEffect, useState } from 'react'
import { App as AntApp, Button, Card, Input, Popconfirm, Space, Table, Tag, Typography } from 'antd'
import dayjs from 'dayjs'
import { api } from '../api'
import { useAuth } from '../auth-context'
import type { ParticipationInfo, TeamDetail } from '../types'

interface InviteCode { code: string; expires_at: number }
interface InviteResult { codes: InviteCode[]; team_size: number; member_count: number }

export default function TeamPanel({ contestId, teamMode = 'team', teamSize = 3, onChanged }: { contestId: number; teamMode?: string; teamSize?: number; onChanged?: () => void }) {
  const { message } = AntApp.useApp()
  const { user } = useAuth()
  const [part, setPart] = useState<ParticipationInfo | null>(null)
  const [team, setTeam] = useState<TeamDetail | null>(null)
  const [invites, setInvites] = useState<InviteCode[]>([])
  const [teamName, setTeamName] = useState('')
  const [joinCode, setJoinCode] = useState('')

  const load = async () => {
    try {
      const r = await api<ParticipationInfo>(`/api/contests/${contestId}/participation`)
      setPart(r.data)
      if (r.data.team_id) {
        const t = await api<TeamDetail>(`/api/contests/${contestId}/teams/${r.data.team_id}`)
        setTeam(t.data)
      } else setTeam(null)
    } catch { /* 未登录等情况忽略 */ }
  }

  useEffect(() => { load() }, [contestId])

  const register = async () => {
    await api(`/api/contests/${contestId}/register`, { method: 'POST' })
    message.success('报名成功')
    load(); onChanged?.()
  }

  const createTeam = async () => {
    if (!teamName.trim()) return
    const r = await api(`/api/contests/${contestId}/teams`, { method: 'POST', body: JSON.stringify({ name: teamName }) })
    if (r.code === 1001) message.warning('队名已存在')
    else { message.success('队伍已创建'); setTeamName(''); load(); onChanged?.() }
  }

  const genInvite = async () => {
    if (!team) return
    const r = await api<InviteResult>(`/api/contests/${contestId}/teams/${team.id}/invites`, { method: 'POST' })
    setInvites(r.data.codes)
    message.success(r.message)
  }

  const join = async () => {
    if (!joinCode.trim()) return
    await api(`/api/contests/${contestId}/join`, { method: 'POST', body: JSON.stringify({ code: joinCode }) })
    message.success('加入成功')
    setJoinCode(''); load(); onChanged?.()
  }

  const leave = async () => {
    if (!team) return
    const r = await api<{ dissolved?: boolean }>(`/api/contests/${contestId}/teams/${team.id}/leave`, { method: 'POST' })
    message.success(r.data?.dissolved ? '已解散队伍' : '已退出队伍')
    load(); onChanged?.()
  }

  const isCaptain = !!user && !!team?.members.some((m) => m.user_id === user.id && m.member_role === 'captain')
  const memberCount = team?.members.length ?? 0
  const remaining = Math.max(0, teamSize - memberCount)

  if (!part) return null

  if (!part.registered) {
    return (
      <Card title={teamMode === 'solo' ? '报名参赛' : '报名与组队'} size="small">
        <Space direction="vertical" style={{ width: '100%' }}>
          <Button type="primary" block onClick={register}>报名参赛</Button>
          {teamMode === 'solo' ? (
            <Typography.Text type="secondary" style={{ fontSize: 12 }}>本场为单人赛，报名后独立参赛</Typography.Text>
          ) : (
            <Space.Compact style={{ width: '100%' }}>
              <Input placeholder="使用邀请码加入队伍" value={joinCode} onChange={(e) => setJoinCode(e.target.value)} />
              <Button onClick={join}>加入</Button>
            </Space.Compact>
          )}
        </Space>
      </Card>
    )
  }

  return (
    <Card title={teamMode === 'solo' ? '我的参赛' : `我的队伍 · ${team?.name ?? ''}（${memberCount}/${teamSize} 人）`} size="small">
      <Space direction="vertical" size={12} style={{ width: '100%' }}>
        {part.status === 'banned' && <Tag color="red">本场已停用</Tag>}
        {teamMode === 'solo' && <Typography.Text type="secondary" style={{ fontSize: 12 }}>本场为单人赛，无需组队</Typography.Text>}
        <Table
          rowKey="user_id"
          size="small"
          pagination={false}
          dataSource={team?.members ?? []}
          columns={[
            { title: '成员', dataIndex: 'username' },
            { title: '角色', dataIndex: 'member_role', width: 100, render: (r: string) => (r === 'captain' ? <Tag color="blue">队长</Tag> : <Tag>队员</Tag>) },
          ]}
          locale={{ emptyText: <Typography.Text type="secondary">暂无成员</Typography.Text> }}
        />
        {teamMode !== 'solo' && isCaptain && (
          <>
            <Space.Compact style={{ width: '100%' }}>
              <Input placeholder="新队名" value={teamName} onChange={(e) => setTeamName(e.target.value)} />
              <Button onClick={createTeam}>建队/改名</Button>
            </Space.Compact>
            <Space direction="vertical" size={4} style={{ width: '100%' }}>
              <Button onClick={genInvite} disabled={remaining === 0}>
                生成邀请码（{remaining > 0 ? `${remaining} 个` : '队伍已满'}）
              </Button>
              {invites.length > 0 && (
                <>
                  {invites.map((iv) => (
                    <Typography.Text key={iv.code} copyable className="mono">{iv.code}</Typography.Text>
                  ))}
                  <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                    有效期至 {dayjs(invites[0].expires_at * 1000).format('YYYY-MM-DD HH:mm')}，每个邀请码仅供一人使用，用后失效
                  </Typography.Text>
                </>
              )}
            </Space>
          </>
        )}
        <Popconfirm
          title={teamMode !== 'solo' && isCaptain && (team?.members.length ?? 0) > 1
            ? '你是队长，退出将解散整个队伍，确认？'
            : '确认退出队伍？'}
          onConfirm={leave}
        >
          <Button danger size="small">退出队伍</Button>
        </Popconfirm>
      </Space>
    </Card>
  )
}
