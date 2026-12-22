export interface ContestItem {
  id: number
  title: string
  status: string
  team_mode: string
  team_size: number
  start_at: number | null
  end_at: number | null
  is_dark_mode: number
  timeout_minutes: number
  timeout_rate: number
  can_manage: boolean
  registered: boolean
  participant_status: string | null
  team_id: number | null
  team_name: string | null
}

export interface ChallengeItem {
  id: number
  title: string
  category: string | null
  difficulty: string | null
  score: number
  solved: boolean
  is_dynamic: number
  is_published: number
}

export interface ChallengeDetail extends ChallengeItem {
  description: string | null
  attachments: { id: number; file_name: string; file_size: number }[]
}

export interface ScoreboardRow {
  rank: number
  team_id: number
  team_name: string
  total_score: number
  solved_count: number
  last_solve_at: number
}

export interface AnnouncementItem {
  id: number
  title: string
  content: string | null
  created_at: number
}

export interface ParticipationInfo {
  registered: boolean
  status: string | null
  team_id: number | null
  team_name: string | null
}

export interface TeamDetail {
  id: number
  name: string
  status: string
  members: { user_id: number; username: string; member_role: string }[]
}

export interface InstanceInfo {
  id: number
  status: string
  access_url: string
  expires_at: number | null
  dynamic_flag?: string
}

export const CATEGORY_COLOR: Record<string, string> = {
  web: 'blue', pwn: 'red', crypto: 'green', misc: 'purple', reverse: 'orange', forensics: 'cyan',
}
export const DIFFICULTY_COLOR: Record<string, string> = {
  easy: 'green', medium: 'orange', hard: 'red', insane: 'magenta',
}
