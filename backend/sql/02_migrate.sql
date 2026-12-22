-- cyber-range-pro · 旧库迁移脚本（从早期 schema 升级到当前 schema）
-- 适用：已存在旧版 23 表（缺少以下扩展列）的 SQLite 库。
-- 说明：
--   * 应用启动时 init_db() 会自动做同样的「幂等」迁移（先检查列是否存在再补），
--     新库无需执行本脚本；已由应用迁移过的库请勿重复执行。
--   * 执行顺序见 docs/数据库初始化与迁移.md
--   * 在仓库根目录执行：sqlite3 backend/cyber.db < backend/sql/02_migrate.sql

BEGIN TRANSACTION;

-- 1) users：账号有效期（到期禁止新建会话/已有会话失效）
ALTER TABLE users ADD COLUMN expires_at INTEGER;

-- 2) competitions：赛制、队伍人数上限、榜单冻结边界、超时扣分
ALTER TABLE competitions ADD COLUMN team_mode VARCHAR(16) NOT NULL DEFAULT 'team';
ALTER TABLE competitions ADD COLUMN team_size INTEGER NOT NULL DEFAULT 3;
ALTER TABLE competitions ADD COLUMN dark_mode_ledger_id INTEGER;
ALTER TABLE competitions ADD COLUMN timeout_minutes INTEGER NOT NULL DEFAULT 0;
ALTER TABLE competitions ADD COLUMN timeout_rate FLOAT NOT NULL DEFAULT 0.5;

-- 3) team_members：同一用户在同一场比赛只能报名一次（补列 → 回填 → 唯一索引）
ALTER TABLE team_members ADD COLUMN competition_id INTEGER;
UPDATE team_members
SET competition_id = (SELECT t.competition_id FROM teams t WHERE t.id = team_members.team_id);
CREATE UNIQUE INDEX IF NOT EXISTS uk_team_members_comp_user
  ON team_members (competition_id, user_id);

COMMIT;
