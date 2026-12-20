import { useEffect, useState } from 'react'
import { Card, Empty, Tabs, Typography } from 'antd'
import { api } from '../api'
import type { ContestItem } from '../types'
import ParticipantManager from '../components/ParticipantManager'

export default function ContestManage() {
  const [contests, setContests] = useState<ContestItem[]>([])

  useEffect(() => {
    api<ContestItem[]>('/api/contests').then((r) => setContests(r.data.filter((c) => c.can_manage))).catch(() => {})
  }, [])

  return (
    <div className="page-wrap">
      <Typography.Title level={4} style={{ marginTop: 0 }}>赛事管理</Typography.Title>
      {contests.length === 0 ? (
        <Card><Empty description="暂无有管理权限的赛事" /></Card>
      ) : (
        <Tabs items={contests.map((c) => ({ key: String(c.id), label: c.title, children: <ParticipantManager contestId={c.id} /> }))} />
      )}
    </div>
  )
}
