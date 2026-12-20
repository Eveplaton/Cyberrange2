import { useEffect, useState } from 'react'
import { App as AntApp, Button, Card, Input, Space, Tag, Typography } from 'antd'
import { api } from '../api'
import { useAuth } from '../auth-context'
import type { ParticipationInfo, TeamDetail } from '../types'

export default function TeamPanel({ contestId, onChanged }: { contestId: number; onChanged?: () => void }) {
  const { message } = AntApp.useApp()
  const { user } = useAuth()
  const [part, setPart] = useState<ParticipationInfo | null>(null)
  const [team, setTeam] = useState<TeamDetail | null>(null)
  const [invite, setInvite] = useState<string | null>(null)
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
    const r = await api<{ code: string }>(`/api/contests/${contestId}/teams/${team.id}/invites`, { method: 'POST' })
    setInvite(r.data.code)
  }

  const join = async () => {
    if (!joinCode.trim()) return
    await api(`/api/contests/${contestId}/join`, { method: 'POST', body: JSON.stringify({ code: joinCode }) })
    message.success('加入成功')
    setJoinCode(''); load(); onChanged?.()
  }

  const leave = async () => {
    if (!team) return
    await api(`/api/contests/${contestId}/teams/${team.id}/leave`, { method: 'POST' })
    message.success('已退出队伍')
    load(); onChanged?.()
  }

  const isCaptain = !!user && !!team?.members.some((m) => m.user_id === user.id && m.member_role === 'captain')

  if (!part) return null

  if (!part.registered) {
    return (
      <Card title="报名与组队" size="small">
        <Space direction="vertical" style={{ width: '100%' }}>
          <Button type="primary" block onClick={register}>报名参赛</Button>
          <Space.Compact style={{ width: '100%' }}>
            <Input placeholder="使用邀请码加入队伍" value={joinCode} onChange={(e) => setJoinCode(e.target.value)} />
            <Button onClick={join}>加入</Button>
          </Space.Compact>
        </Space>
      </Card>
    )
  }

  return (
    <Card title={`我的队伍 · ${team?.name ?? ''}`} size="small">
      <Space direction="vertical" style={{ width: '100%' }}>
        {part.status === 'banned' && <Tag color="red">本场已停用</Tag>}
        <div>
          {team?.members.map((m) => (
            <Tag key={m.user_id} color={m.member_role === 'captain' ? 'blue' : 'default'}>
              {m.username}{m.member_role === 'captain' ? '（队长）' : ''}
            </Tag>
          ))}
        </div>
        {isCaptain && (
          <>
            <Space.Compact style={{ width: '100%' }}>
              <Input placeholder="新队名" value={teamName} onChange={(e) => setTeamName(e.target.value)} />
              <Button onClick={createTeam}>建队/改名</Button>
            </Space.Compact>
            <Space>
              <Button onClick={genInvite}>生成邀请码</Button>
              {invite && <Typography.Text copyable className="mono">{invite}</Typography.Text>}
            </Space>
          </>
        )}
        <Button danger size="small" onClick={leave}>退出队伍</Button>
      </Space>
    </Card>
  )
}
