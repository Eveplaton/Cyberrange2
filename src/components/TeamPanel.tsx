import { useEffect, useState } from 'react'
import { App as AntApp, Button, Card, Input, Popconfirm, Space, Table, Tag, Typography } from 'antd'
import dayjs from 'dayjs'
import { api } from '../api'
import { useAuth } from '../auth-context'
import type { ParticipationInfo, TeamDetail } from '../types'

interface InviteInfo { code: string; expires_at: number }

export default function TeamPanel({ contestId, teamMode = 'team', onChanged }: { contestId: number; teamMode?: string; onChanged?: () => void }) {
  const { message } = AntApp.useApp()
  const { user } = useAuth()
  const [part, setPart] = useState<ParticipationInfo | null>(null)
  const [team, setTeam] = useState<TeamDetail | null>(null)
  const [invite, setInvite] = useState<InviteInfo | null>(null)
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
    const r = await api<InviteInfo>(`/api/contests/${contestId}/teams/${team.id}/invites`, { method: 'POST' })
    setInvite(r.data)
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
    <Card title={teamMode === 'solo' ? '我的参赛' : `我的队伍 · ${team?.name ?? ''}`} size="small">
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
              <Button onClick={genInvite}>生成邀请码</Button>
              {invite && (
                <>
                  <Typography.Text copyable className="mono">{invite.code}</Typography.Text>
                  <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                    有效期至 {dayjs(invite.expires_at * 1000).format('YYYY-MM-DD HH:mm')}，仅供一人使用，用后失效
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
