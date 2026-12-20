import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { Card, Col, Row, Typography } from 'antd'
import { api } from '../api'
import type { ContestItem } from '../types'
import ChallengePanel from '../components/ChallengePanel'
import Scoreboard from '../components/Scoreboard'

export default function Play() {
  const { id } = useParams()
  const cid = Number(id)
  const [contest, setContest] = useState<ContestItem | null>(null)

  useEffect(() => {
    api<ContestItem>(`/api/contests/${cid}`).then((r) => setContest(r.data)).catch(() => {})
  }, [cid])

  return (
    <div className="page-wrap">
      <Typography.Title level={4} style={{ marginTop: 0 }}>参赛区 · {contest?.title}</Typography.Title>
      <Row gutter={16}>
        <Col xs={24} lg={16}>
          <ChallengePanel contestId={cid} />
        </Col>
        <Col xs={24} lg={8}>
          <Card title="排行榜"><Scoreboard contestId={cid} /></Card>
        </Col>
      </Row>
    </div>
  )
}
