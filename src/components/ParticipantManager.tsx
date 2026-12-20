import { useEffect, useState } from 'react'
import { App as AntApp, Button, Input, Popconfirm, Space, Table, Tag } from 'antd'
import { api } from '../api'

interface ParticipantRow {
  number: number; user_id: number; username: string
  team_id: number; team_name: string; member_role: string; status: string
}

export default function ParticipantManager({ contestId }: { contestId: number }) {
  const { message } = AntApp.useApp()
  const [rows, setRows] = useState<ParticipantRow[]>([])
  const [username, setUsername] = useState('')

  const load = () => api<ParticipantRow[]>(`/api/contests/${contestId}/participants`).then((r) => setRows(r.data)).catch(() => {})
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

  const setStatus = async (uid: number, status: string) => {
    await api(`/api/contests/${contestId}/participants/${uid}/status`, { method: 'PATCH', body: JSON.stringify({ status }) })
    message.success('已更新状态'); load()
  }

  return (
    <Space direction="vertical" size={12} style={{ width: '100%' }}>
      <Space.Compact style={{ width: 400 }}>
        <Input placeholder="按用户名添加选手" value={username} onChange={(e) => setUsername(e.target.value)} onPressEnter={add} />
        <Button type="primary" onClick={add}>添加到名单</Button>
      </Space.Compact>
      <Table rowKey="user_id" size="middle" dataSource={rows} pagination={false}
        columns={[
          { title: '编号', dataIndex: 'number', width: 70 },
          { title: '用户名', dataIndex: 'username' },
          { title: '队伍', dataIndex: 'team_name' },
          { title: '角色', dataIndex: 'member_role', render: (r) => (r === 'captain' ? '队长' : '队员') },
          { title: '状态', dataIndex: 'status', render: (s) => (s === 'active' ? <Tag color="green">正常</Tag> : <Tag color="red">停用</Tag>) },
          {
            title: '操作', render: (_, row) => (
              <Space>
                {row.status === 'active'
                  ? <Button size="small" danger onClick={() => setStatus(row.user_id, 'banned')}>停用</Button>
                  : <Button size="small" onClick={() => setStatus(row.user_id, 'active')}>启用</Button>}
                <Popconfirm title="移出名单？" onConfirm={() => remove(row.user_id)}>
                  <Button size="small" danger>移除</Button>
                </Popconfirm>
              </Space>
            ),
          },
        ]} />
    </Space>
  )
}
