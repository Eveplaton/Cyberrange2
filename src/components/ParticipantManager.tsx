import { useEffect, useState } from 'react'
import { App as AntApp, Button, Input, Popconfirm, Space, Table, Tag } from 'antd'
import { api } from '../api'

interface Member { user_id: number; username: string; member_role: string }
interface TeamRow { number: number; id: number; name: string; status: string; members: Member[] }

export default function ParticipantManager({ contestId }: { contestId: number }) {
  const { message } = AntApp.useApp()
  const [teams, setTeams] = useState<TeamRow[]>([])
  const [username, setUsername] = useState('')

  const load = () => api<TeamRow[]>(`/api/contests/${contestId}/teams`).then((r) => setTeams(r.data)).catch(() => {})
  useEffect(() => { load() }, [contestId])

  const add = async () => {
    if (!username.trim()) return
    await api(`/api/contests/${contestId}/participants`, { method: 'POST', body: JSON.stringify({ username }) })
    message.success('已加入名单'); setUsername(''); load()
  }

  const remove = async (uid: number) => {
    await api(`/api/contests/${contestId}/participants/${uid}`, { method: 'DELETE' })
    message.success('已移出名单'); load()
  }

  const setStatus = async (tid: number, status: string) => {
    await api(`/api/contests/${contestId}/teams/${tid}/status`, { method: 'PATCH', body: JSON.stringify({ status }) })
    message.success('已更新状态'); load()
  }

  return (
    <Space direction="vertical" size={12} style={{ width: '100%' }}>
      <Space.Compact style={{ width: 400 }}>
        <Input placeholder="按用户名添加选手（自动建 1 人队）" value={username} onChange={(e) => setUsername(e.target.value)} onPressEnter={add} />
        <Button type="primary" onClick={add}>添加到名单</Button>
      </Space.Compact>
      <Table
        rowKey="id"
        size="middle"
        dataSource={teams}
        pagination={false}
        expandable={{
          expandedRowRender: (row) => (
            <Table
              rowKey="user_id"
              size="small"
              pagination={false}
              dataSource={row.members}
              columns={[
                { title: '用户名', dataIndex: 'username' },
                { title: '角色', dataIndex: 'member_role', width: 120, render: (r: string) => (r === 'captain' ? <Tag color="blue">队长</Tag> : <Tag>队员</Tag>) },
                { title: '操作', width: 100, render: (_, m: Member) => (
                  <Popconfirm title="移出该成员？" onConfirm={() => remove(m.user_id)}>
                    <Button size="small" danger>移除</Button>
                  </Popconfirm>
                ) },
              ]}
            />
          ),
        }}
        columns={[
          { title: '编号', dataIndex: 'number', width: 70 },
          { title: '队伍名称', dataIndex: 'name' },
          { title: '成员数', dataIndex: 'members', width: 90, render: (m: Member[]) => m.length },
          { title: '状态', dataIndex: 'status', width: 90, render: (s: string) => (s === 'active' ? <Tag color="green">正常</Tag> : <Tag color="red">停用</Tag>) },
          {
            title: '操作', width: 100, render: (_, row: TeamRow) => (
              row.status === 'active'
                ? <Button size="small" danger onClick={() => setStatus(row.id, 'banned')}>停用</Button>
                : <Button size="small" onClick={() => setStatus(row.id, 'active')}>启用</Button>
            ),
          },
        ]}
      />
    </Space>
  )
}
