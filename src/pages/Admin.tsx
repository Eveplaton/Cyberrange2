import { useEffect, useState } from 'react'
import { App as AntApp, Button, Card, Form, Input, Modal, Popconfirm, Select, Space, Table, Tabs, Tag, Typography } from 'antd'
import dayjs from 'dayjs'
import { api } from '../api'
import { hasPerm, useAuth } from '../auth-context'

interface UserRow { id: number; username: string; status: string; expires_at: number | null; created_at: number }
interface RoleRow { id: number; code: string; name: string; permission_ids: number[] }
interface PermissionRow { id: number; code: string; name: string }
interface AuditRow {
  id: number; actor: { id: number; username: string }; action: string; result: string | null
  target: string | null; before_snapshot: string | null; after_snapshot: string | null; created_at: number
}

export default function Admin() {
  const { message } = AntApp.useApp()
  const { user } = useAuth()
  const [users, setUsers] = useState<UserRow[]>([])
  const [roles, setRoles] = useState<RoleRow[]>([])
  const [perms, setPerms] = useState<PermissionRow[]>([])
  const [audit, setAudit] = useState<AuditRow[]>([])
  const [q, setQ] = useState('')
  const [userModal, setUserModal] = useState(false)
  const [resetTarget, setResetTarget] = useState<UserRow | null>(null)
  const [roleTarget, setRoleTarget] = useState<UserRow | null>(null)
  const [roleModal, setRoleModal] = useState(false)
  const [importModal, setImportModal] = useState(false)
  const [userForm] = Form.useForm()
  const [importForm] = Form.useForm()
  const [resetForm] = Form.useForm()
  const [roleForm] = Form.useForm()
  const [roleCreateForm] = Form.useForm()

  const loadUsers = () => api<UserRow[]>(`/api/users?q=${encodeURIComponent(q)}`).then((r) => setUsers(r.data)).catch(() => {})
  const loadRoles = () => api<RoleRow[]>('/api/roles').then((r) => setRoles(r.data)).catch(() => {})
  const loadPerms = () => api<PermissionRow[]>('/api/permissions').then((r) => setPerms(r.data)).catch(() => {})
  const loadAudit = () => api<AuditRow[]>('/api/audit-logs?limit=100').then((r) => setAudit(r.data)).catch(() => {})

  useEffect(() => { loadUsers(); loadRoles(); loadPerms(); loadAudit() }, [])

  const createUser = async (values: { username: string; password: string }) => {
    const r = await api('/api/users', { method: 'POST', body: JSON.stringify(values) })
    if (r.code === 1001) message.warning('用户名已存在')
    else { message.success('创建成功'); setUserModal(false); userForm.resetFields(); loadUsers() }
  }

  const doImport = async (values: { text: string }) => {
    const users = values.text.split('\n').map((l) => l.trim()).filter(Boolean).map((line) => {
      const [username, password] = line.split(/[,，\t]/).map((s) => s.trim())
      return { username: username || '', password: password || '' }
    })
    const r = await api<{ success_count: number; failed: { username: string; reason: string }[] }>(
      '/api/users/import', { method: 'POST', body: JSON.stringify({ users }) })
    if (r.data.failed.length) {
      Modal.warning({
        title: `成功 ${r.data.success_count} 个，失败 ${r.data.failed.length} 个`,
        content: r.data.failed.map((f) => `${f.username || '(空)'}：${f.reason}`).join('；'),
      })
    } else {
      message.success(`导入成功 ${r.data.success_count} 个`)
    }
    setImportModal(false); importForm.resetFields(); loadUsers()
  }

  const setStatus = async (row: UserRow, status: string) => {
    await api(`/api/users/${row.id}/status`, { method: 'PATCH', body: JSON.stringify({ status }) })
    message.success(status === 'ban' ? '已停用' : '已启用')
    loadUsers()
  }

  const resetPassword = async (values: { password: string }) => {
    if (!resetTarget) return
    await api(`/api/users/${resetTarget.id}/reset-password`, { method: 'POST', body: JSON.stringify(values) })
    message.success('密码已重置'); setResetTarget(null); resetForm.resetFields()
  }

  const openRoles = async (row: UserRow) => {
    setRoleTarget(row)
    const r = await api<{ role_ids: number[] }>(`/api/users/${row.id}/roles`)
    roleForm.setFieldsValue({ role_ids: r.data.role_ids })
  }

  const saveRoles = async (values: { role_ids?: number[] }) => {
    if (!roleTarget) return
    await api(`/api/users/${roleTarget.id}/roles`, { method: 'PUT', body: JSON.stringify({ role_ids: values.role_ids || [] }) })
    message.success('角色已更新'); setRoleTarget(null); loadUsers()
  }

  const createRole = async (values: { code: string; name: string; permission_ids?: number[] }) => {
    const r = await api('/api/roles', { method: 'POST', body: JSON.stringify({ ...values, permission_ids: values.permission_ids || [] }) })
    if (r.code === 1001) message.warning('角色代码已存在')
    else { message.success('角色已创建'); setRoleModal(false); roleCreateForm.resetFields(); loadRoles() }
  }

  const deleteRole = async (row: RoleRow) => {
    await api(`/api/roles/${row.id}`, { method: 'DELETE' })
    message.success('已删除'); loadRoles()
  }

  const deleteUser = async (row: UserRow) => {
    await api(`/api/users/${row.id}`, { method: 'DELETE' })
    message.success('已删除'); loadUsers()
  }

  const permOptions = perms.map((p) => ({ value: p.id, label: `${p.name}（${p.code}）` }))
  const roleOptions = roles.map((r) => ({ value: r.id, label: `${r.name}（${r.code}）` }))

  return (
    <div className="page-wrap">
      <Typography.Title level={4} style={{ marginTop: 0 }}>后台管理</Typography.Title>
      <Tabs
        items={[
          {
            key: 'users', label: '用户管理',
            children: (
              <Card>
                <Space style={{ width: '100%', justifyContent: 'space-between', marginBottom: 12 }}>
                  <Space.Compact style={{ width: 360 }}>
                    <Input placeholder="按用户名搜索" value={q} onChange={(e) => setQ(e.target.value)} onPressEnter={loadUsers} />
                    <Button onClick={loadUsers}>搜索</Button>
                  </Space.Compact>
                  {hasPerm(user, 'user:manage') && (
                    <Space>
                      <Button type="primary" onClick={() => setUserModal(true)}>新建用户</Button>
                      <Button onClick={() => setImportModal(true)}>批量导入</Button>
                    </Space>
                  )}
                </Space>
                <Table rowKey="id" size="middle" dataSource={users} pagination={{ pageSize: 10 }}
                  columns={[
                    { title: 'ID', dataIndex: 'id', width: 60 },
                    { title: '用户名', dataIndex: 'username' },
                    { title: '状态', dataIndex: 'status', render: (s) => (s === 'active' ? <Tag color="green">正常</Tag> : <Tag color="red">停用</Tag>) },
                    { title: '有效期', dataIndex: 'expires_at', render: (t) => (t ? dayjs(t * 1000).format('YYYY-MM-DD') : '永久') },
                    { title: '创建时间', dataIndex: 'created_at', render: (t) => dayjs(t * 1000).format('YYYY-MM-DD HH:mm') },
                    {
                      title: '操作', render: (_, row) => (
                        <Space wrap>
                          {hasPerm(user, 'user:manage') && (
                            <>
                              <Button size="small" onClick={() => setStatus(row, row.status === 'active' ? 'ban' : 'active')}>
                                {row.status === 'active' ? '停用' : '启用'}
                              </Button>
                              <Button size="small" onClick={() => setResetTarget(row)}>重置密码</Button>
                              {row.username !== 'admin' && (
                                <Popconfirm title="删除该用户？" onConfirm={() => deleteUser(row)}>
                                  <Button size="small" danger>删除</Button>
                                </Popconfirm>
                              )}
                            </>
                          )}
                          {hasPerm(user, 'role:manage') && <Button size="small" onClick={() => openRoles(row)}>分配角色</Button>}
                        </Space>
                      ),
                    },
                  ]} />
              </Card>
            ),
          },
          {
            key: 'roles', label: '角色管理',
            children: (
              <Card>
                <Space style={{ width: '100%', justifyContent: 'flex-end', marginBottom: 12 }}>
                  {hasPerm(user, 'role:manage') && <Button type="primary" onClick={() => setRoleModal(true)}>新建角色</Button>}
                </Space>
                <Table rowKey="id" size="middle" dataSource={roles} pagination={false}
                  columns={[
                    { title: '代码', dataIndex: 'code' },
                    { title: '名称', dataIndex: 'name' },
                    { title: '权限数', dataIndex: 'permission_ids', render: (ids: number[]) => ids.length },
                    {
                      title: '操作', render: (_, row) => (
                        (row.code !== 'admin' && row.code !== 'player' && hasPerm(user, 'role:manage')) ? (
                          <Popconfirm title="删除该角色？" onConfirm={() => deleteRole(row)}>
                            <Button size="small" danger>删除</Button>
                          </Popconfirm>
                        ) : null
                      ),
                    },
                  ]} />
              </Card>
            ),
          },
          {
            key: 'audit', label: '操作审计',
            children: (
              <Card>
                <Table rowKey="id" size="small" dataSource={audit} pagination={{ pageSize: 15 }}
                  columns={[
                    { title: '时间', dataIndex: 'created_at', width: 150, render: (t) => dayjs(t * 1000).format('MM-DD HH:mm:ss') },
                    { title: '操作人', dataIndex: ['actor', 'username'], width: 120 },
                    { title: '操作', dataIndex: 'action' },
                    { title: '结果', dataIndex: 'result', width: 90, render: (r) => (r === 'denied' ? <Tag color="red">拒绝</Tag> : <Tag color="green">成功</Tag>) },
                    { title: '对象', dataIndex: 'target', ellipsis: true },
                  ]} />
              </Card>
            ),
          },
        ]}
      />

      <Modal open={userModal} title="新建用户" onCancel={() => setUserModal(false)} onOk={() => userForm.submit()} okText="创建">
        <Form form={userForm} layout="vertical" onFinish={createUser}>
          <Form.Item name="username" label="用户名" rules={[{ required: true, message: '请输入用户名' }]}><Input /></Form.Item>
          <Form.Item name="password" label="初始密码" rules={[{ required: true, message: '请输入初始密码' }]}><Input.Password /></Form.Item>
        </Form>
      </Modal>

      <Modal open={!!resetTarget} title={`重置密码 · ${resetTarget?.username}`} onCancel={() => setResetTarget(null)} onOk={() => resetForm.submit()} okText="重置">
        <Form form={resetForm} layout="vertical" onFinish={resetPassword}>
          <Form.Item name="password" label="新密码" rules={[{ required: true, message: '请输入新密码' }]}><Input.Password /></Form.Item>
        </Form>
      </Modal>

      <Modal open={!!roleTarget} title={`分配角色 · ${roleTarget?.username}`} onCancel={() => setRoleTarget(null)} onOk={() => roleForm.submit()} okText="保存">
        <Form form={roleForm} layout="vertical" onFinish={saveRoles}>
          <Form.Item name="role_ids" label="全局角色">
            <Select mode="multiple" options={roleOptions} placeholder="勾选要分配的角色" />
          </Form.Item>
        </Form>
      </Modal>

      <Modal open={roleModal} title="新建角色" onCancel={() => setRoleModal(false)} onOk={() => roleCreateForm.submit()} okText="创建">
        <Form form={roleCreateForm} layout="vertical" onFinish={createRole}>
          <Form.Item name="code" label="代码" rules={[{ required: true, message: '请输入代码' }]}><Input placeholder="如 acct_admin" /></Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true, message: '请输入名称' }]}><Input placeholder="如 账号管理员" /></Form.Item>
          <Form.Item name="permission_ids" label="权限">
            <Select mode="multiple" options={permOptions} placeholder="勾选权限" optionFilterProp="label" />
          </Form.Item>
        </Form>
      </Modal>

      <Modal open={importModal} title="批量导入用户" onCancel={() => setImportModal(false)} onOk={() => importForm.submit()} okText="导入" width={560}>
        <Form form={importForm} layout="vertical" onFinish={doImport}>
          <Form.Item name="text" label="账号列表" rules={[{ required: true, message: '请输入账号' }]}
            extra="每行一个账号，格式「用户名,密码」，用逗号/顿号/制表符分隔">
            <Input.TextArea rows={8} placeholder={'alice,pass12345\nbob,pass12345'} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  )
}
