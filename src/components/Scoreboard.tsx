import { useEffect, useState } from 'react'
import { Alert, Table, Tag, Typography } from 'antd'
import { api } from '../api'
import type { ScoreboardRow } from '../types'

export default function Scoreboard({ contestId }: { contestId: number }) {
  const [rows, setRows] = useState<ScoreboardRow[]>([])
  const [dark, setDark] = useState(false)

  useEffect(() => {
    api<{ dark: boolean; list: ScoreboardRow[] }>(`/api/contests/${contestId}/scoreboard`)
      .then((r) => { setRows(r.data.list); setDark(r.data.dark) })
      .catch(() => {})
  }, [contestId])

  return (
    <div>
      {dark && <Alert type="warning" showIcon style={{ marginBottom: 12 }} message="已进入暗色模式，排行榜冻结" />}
      <Table
        rowKey="team_id"
        size="middle"
        pagination={false}
        dataSource={rows}
        columns={[
          { title: '排名', dataIndex: 'rank', width: 80, render: (v: number) => (v === 1 ? <Tag color="gold">#{v}</Tag> : `#${v}`) },
          { title: '队伍', dataIndex: 'team_name' },
          { title: '总分', dataIndex: 'total_score', width: 100, align: 'right' },
          { title: '解出', dataIndex: 'solved_count', width: 90, align: 'right' },
        ]}
        locale={{ emptyText: <Typography.Text type="secondary">暂无队伍</Typography.Text> }}
      />
    </div>
  )
}
