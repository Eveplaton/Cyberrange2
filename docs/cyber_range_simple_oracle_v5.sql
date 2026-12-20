-- ============================================================================
-- Cyber Range - RBAC & CTF module - Oracle 11g (23 tables, v5)
-- v4 kept as-is; v5 fixes:
--   1) container_port_mappings: add active_flag; uk_cpm_host now on
--      (host_port, protocol, active_flag) -> port released on recycle (NULL dup ok)
--   2) challenges: add category + difficulty (filter by direction / level)
--   3) blood_rules: UNIQUE(competition_id, rank_start, rank_end) prevents
--      exact duplicate ranges (partial overlap still checked in app layer)
--   4) teams: add status (active | banned) for team-level ban
--   5) new writeups table (team/player solution reports)
-- ER/Studio 8.0 compatible: ASCII only, no CHECK / DEFAULT / COMMENT.
--   (CREATE INDEX at the end is for the database build; delete before import.)
-- Tables are topologically sorted (parent before child); PK/UK/FK inline.
-- Self-increment via seq_* sequences (NEXTVAL on insert).
-- Import to ER/Studio: File > Import File... > SQL File, platform = Oracle 10g/11g
-- Run in sqlplus: @cyber_range_simple_oracle_v5.sql
-- ============================================================================

-- ===== Phase 1 [player]: platform-level RBAC (5 tables) =====

CREATE TABLE users (
  id             NUMBER(19)      NOT NULL,
  username       VARCHAR2(64)    NOT NULL,   -- unique login name
  password_hash  VARCHAR2(255)   NOT NULL,   -- hashed, never plaintext
  status         VARCHAR2(16)    NOT NULL,   -- active | ban
  created_at     TIMESTAMP       NOT NULL,
  CONSTRAINT pk_users PRIMARY KEY (id),
  CONSTRAINT uk_users_username UNIQUE (username)
);

CREATE TABLE roles (
  id     NUMBER(19)    NOT NULL,
  code   VARCHAR2(32)  NOT NULL,   -- admin | operator | player
  name   VARCHAR2(64)  NOT NULL,
  CONSTRAINT pk_roles PRIMARY KEY (id),
  CONSTRAINT uk_roles_code UNIQUE (code)
);

CREATE TABLE permissions (
  id     NUMBER(19)    NOT NULL,
  code   VARCHAR2(64)  NOT NULL,   -- e.g. challenge:manage
  name   VARCHAR2(64)  NOT NULL,
  CONSTRAINT pk_permissions PRIMARY KEY (id),
  CONSTRAINT uk_permissions_code UNIQUE (code)
);

-- Cross-competition role reserved: competition_id = 0 means a global role
-- (e.g. super admin); auth checks global roles first, then current competition.
-- No FK on competition_id because 0 has no matching competitions row.
CREATE TABLE user_roles (
  user_id        NUMBER(19)  NOT NULL,
  role_id        NUMBER(19)  NOT NULL,
  competition_id NUMBER(19)  NOT NULL,   -- 0 = global; >0 = scoped to that competition
  granted_by     NUMBER(19),             -- FK: who granted this role
  granted_at     TIMESTAMP,              -- grant time
  CONSTRAINT pk_user_roles PRIMARY KEY (user_id, role_id, competition_id),
  CONSTRAINT fk_user_roles_user FOREIGN KEY (user_id) REFERENCES users (id),
  CONSTRAINT fk_user_roles_role FOREIGN KEY (role_id) REFERENCES roles (id),
  CONSTRAINT fk_user_roles_grantor FOREIGN KEY (granted_by) REFERENCES users (id)
);

CREATE TABLE role_permissions (
  role_id        NUMBER(19)  NOT NULL,   -- many-to-many, split into join table
  permission_id  NUMBER(19)  NOT NULL,
  CONSTRAINT pk_role_permissions PRIMARY KEY (role_id, permission_id),
  CONSTRAINT fk_role_permissions_role FOREIGN KEY (role_id) REFERENCES roles (id),
  CONSTRAINT fk_role_permissions_perm FOREIGN KEY (permission_id) REFERENCES permissions (id)
);

-- ===== competitions (parent of teams / challenges, placed first) =====

CREATE TABLE competitions (
  id             NUMBER(19)    NOT NULL,
  title          VARCHAR2(128) NOT NULL,
  start_at       TIMESTAMP,
  end_at         TIMESTAMP,
  status         VARCHAR2(16)  NOT NULL,   -- draft | running | paused | ended
  paused_start   TIMESTAMP,                 -- pause interval start
  paused_end     TIMESTAMP,                 -- pause interval end
  is_dark_mode   NUMBER(1)     NOT NULL,    -- 0/1 dark mode (freeze leaderboard)
  dark_mode_time TIMESTAMP,                 -- dark mode starts at
  created_at     TIMESTAMP     NOT NULL,
  CONSTRAINT pk_competitions PRIMARY KEY (id)
);

-- Blood reward rules by solve rank range (e.g. rank 1 fixed 200, rank 2-3 ratio 0.1).
-- uk_blood_rule_range blocks exactly duplicate ranges; partial overlap in app layer.
CREATE TABLE blood_rules (
  id             NUMBER(19)    NOT NULL,
  competition_id NUMBER(19)    NOT NULL,   -- FK: which competition
  rank_start     NUMBER(10)    NOT NULL,   -- range start rank (1-based)
  rank_end       NUMBER(10)    NOT NULL,   -- range end rank
  bonus_type     VARCHAR2(16)  NOT NULL,   -- fixed | ratio
  bonus_value    NUMBER(10,4)  NOT NULL,   -- fixed points, or ratio (0.1 = 10%)
  created_at     TIMESTAMP     NOT NULL,
  CONSTRAINT pk_blood_rules PRIMARY KEY (id),
  CONSTRAINT uk_blood_rule_range UNIQUE (competition_id, rank_start, rank_end),
  CONSTRAINT fk_blood_comp FOREIGN KEY (competition_id) REFERENCES competitions (id)
);

-- ===== Phase 1 [player]: teams (3 tables) =====
-- one user joins at most one team per competition: enforced in app layer

CREATE TABLE teams (
  id             NUMBER(19)    NOT NULL,   -- solo contest = 1-person team
  competition_id NUMBER(19)    NOT NULL,   -- FK: which competition
  name           VARCHAR2(64)  NOT NULL,   -- unique within a competition
  status         VARCHAR2(16)  NOT NULL,   -- active | banned (team-level ban)
  created_at     TIMESTAMP     NOT NULL,
  CONSTRAINT pk_teams PRIMARY KEY (id),
  CONSTRAINT uk_teams_comp_name UNIQUE (competition_id, name),
  CONSTRAINT fk_teams_competition FOREIGN KEY (competition_id) REFERENCES competitions (id)
);

CREATE TABLE team_members (
  team_id     NUMBER(19)    NOT NULL,
  user_id     NUMBER(19)    NOT NULL,
  member_role VARCHAR2(16)  NOT NULL,   -- captain | member (in-team role, not RBAC)
  joined_at   TIMESTAMP,                -- join time
  CONSTRAINT pk_team_members PRIMARY KEY (team_id, user_id),
  CONSTRAINT fk_team_members_team FOREIGN KEY (team_id) REFERENCES teams (id),
  CONSTRAINT fk_team_members_user FOREIGN KEY (user_id) REFERENCES users (id)
);

CREATE TABLE team_invites (
  id         NUMBER(19)    NOT NULL,   -- one team may have many codes
  team_id    NUMBER(19)    NOT NULL,
  code       VARCHAR2(32)  NOT NULL,   -- unique invite code
  expires_at TIMESTAMP,                -- expired -> 410
  used_by    NUMBER(19),               -- FK: who used it
  used_at    TIMESTAMP,                -- reused -> 409
  created_at TIMESTAMP     NOT NULL,
  CONSTRAINT pk_team_invites PRIMARY KEY (id),
  CONSTRAINT uk_team_invites_code UNIQUE (code),
  CONSTRAINT fk_team_invites_team FOREIGN KEY (team_id) REFERENCES teams (id),
  CONSTRAINT fk_team_invites_user FOREIGN KEY (used_by) REFERENCES users (id)
);

-- ===== Phase 1 [player]: audit log (1 table) =====

CREATE TABLE audit_logs (
  id              NUMBER(19)    NOT NULL,   -- sensitive ops & denied 403 access
  actor_id        NUMBER(19)    NOT NULL,   -- FK: operator
  action          VARCHAR2(64)  NOT NULL,   -- e.g. challenge:manage
  result_code     VARCHAR2(16),             -- success | denied (403)
  target          VARCHAR2(255),            -- operated object
  before_snapshot CLOB,                     -- state before change
  after_snapshot  CLOB,                     -- state after change
  created_at      TIMESTAMP     NOT NULL,
  CONSTRAINT pk_audit_logs PRIMARY KEY (id),
  CONSTRAINT fk_audit_logs_actor FOREIGN KEY (actor_id) REFERENCES users (id)
);

-- ===== Phase 2 [solve]: announcements =====

CREATE TABLE announcements (
  id             NUMBER(19)    NOT NULL,
  competition_id NUMBER(19)    NOT NULL,   -- FK: which competition
  title          VARCHAR2(128) NOT NULL,
  content        CLOB,
  created_at     TIMESTAMP     NOT NULL,
  CONSTRAINT pk_announcements PRIMARY KEY (id),
  CONSTRAINT fk_announcements_competition FOREIGN KEY (competition_id) REFERENCES competitions (id)
);

-- ===== Phase 2 [solve]: challenges, attachments, images, ports, writeups =====

CREATE TABLE challenges (
  id             NUMBER(19)    NOT NULL,
  competition_id NUMBER(19)    NOT NULL,   -- FK: 1 competition : N challenges
  title          VARCHAR2(128) NOT NULL,
  description    CLOB,
  category       VARCHAR2(16),             -- web | pwn | crypto | misc | reverse
  difficulty     VARCHAR2(16),             -- easy | medium | hard | insane
  is_dynamic     NUMBER(1)     NOT NULL,   -- 0 static / 1 docker dynamic
  static_flag    VARCHAR2(255),            -- static answer (NULL for dynamic)
  initial_score  NUMBER(10,2)  NOT NULL,   -- initial points
  decay_step     NUMBER(10,2),             -- points drop per extra solve (dynamic decay)
  low_rate       NUMBER(6,4)   NOT NULL,   -- floor ratio of dynamic decay (e.g. 0.1)
  is_published   NUMBER(1)     NOT NULL,   -- 0/1 visible to players
  created_at     TIMESTAMP     NOT NULL,
  CONSTRAINT pk_challenges PRIMARY KEY (id),
  CONSTRAINT fk_challenges_competition FOREIGN KEY (competition_id) REFERENCES competitions (id)
);

CREATE TABLE challenge_attachments (
  id           NUMBER(19)    NOT NULL,   -- 1 challenge : N attachments
  challenge_id NUMBER(19)    NOT NULL,
  file_name    VARCHAR2(255) NOT NULL,
  file_url     VARCHAR2(500) NOT NULL,
  file_size    NUMBER(19),
  file_hash    VARCHAR2(128),            -- checksum for download integrity
  CONSTRAINT pk_challenge_attachments PRIMARY KEY (id),
  CONSTRAINT fk_attachments_challenge FOREIGN KEY (challenge_id) REFERENCES challenges (id)
);

-- One challenge may require multiple containers (e.g. web + db).
-- Each row is a container template; ports are declared in challenge_image_ports.
CREATE TABLE challenge_images (
  id            NUMBER(19)    NOT NULL,   -- 1 challenge : N container templates
  challenge_id  NUMBER(19)    NOT NULL,
  docker_image  VARCHAR2(255) NOT NULL,   -- image name:tag
  flag_env_name VARCHAR2(64),             -- env var holding dynamic flag, e.g. FLAG
  CONSTRAINT pk_challenge_images PRIMARY KEY (id),
  CONSTRAINT fk_images_challenge FOREIGN KEY (challenge_id) REFERENCES challenges (id)
);

-- Ports a template exposes inside the container (replaces comma-string expose_ports).
-- e.g. (image 300, port 80, tcp); (image 300, port 443, tcp).
CREATE TABLE challenge_image_ports (
  id             NUMBER(19)    NOT NULL,
  image_id       NUMBER(19)    NOT NULL,   -- FK: which challenge_images template
  container_port NUMBER(5)     NOT NULL,   -- port inside the container
  protocol       VARCHAR2(8)   NOT NULL,   -- tcp | udp
  CONSTRAINT pk_challenge_image_ports PRIMARY KEY (id),
  CONSTRAINT uk_img_ports UNIQUE (image_id, container_port, protocol),
  CONSTRAINT fk_img_ports_image FOREIGN KEY (image_id) REFERENCES challenge_images (id)
);

-- Solution reports (WriteUp) written by a team/player for a challenge.
CREATE TABLE writeups (
  id             NUMBER(19)    NOT NULL,
  competition_id NUMBER(19)    NOT NULL,   -- FK
  challenge_id   NUMBER(19)    NOT NULL,   -- FK
  team_id        NUMBER(19),               -- FK: which team
  user_id        NUMBER(19),               -- FK: which member wrote it
  title          VARCHAR2(128) NOT NULL,
  content        CLOB,
  created_at     TIMESTAMP     NOT NULL,
  CONSTRAINT pk_writeups PRIMARY KEY (id),
  CONSTRAINT fk_writeups_competition FOREIGN KEY (competition_id) REFERENCES competitions (id),
  CONSTRAINT fk_writeups_challenge FOREIGN KEY (challenge_id) REFERENCES challenges (id),
  CONSTRAINT fk_writeups_team FOREIGN KEY (team_id) REFERENCES teams (id),
  CONSTRAINT fk_writeups_user FOREIGN KEY (user_id) REFERENCES users (id)
);

-- ===== Phase 2 [solve]: instances & containers (2 + 1 port tables) =====
-- Deploy unit (instances) vs container (instance_containers) split resolves the
-- "1 challenge : N containers" vs "1 running instance per team+challenge" tension.
-- At most 1 running instance per team+challenge: enforced in app layer.

CREATE TABLE instances (
  id             NUMBER(19)    NOT NULL,   -- deploy unit (one "start target" click)
  competition_id NUMBER(19)    NOT NULL,   -- FK
  team_id        NUMBER(19)    NOT NULL,   -- FK
  challenge_id   NUMBER(19)    NOT NULL,   -- FK
  started_by     NUMBER(19),               -- FK: who started this instance
  dynamic_flag   VARCHAR2(255),            -- per-team flag, regenerated on reset
  status         VARCHAR2(16)  NOT NULL,   -- creating | running | destroyed | failed
  expires_at     TIMESTAMP,                -- auto-recycle time
  created_at     TIMESTAMP     NOT NULL,
  CONSTRAINT pk_instances PRIMARY KEY (id),
  CONSTRAINT fk_instances_competition FOREIGN KEY (competition_id) REFERENCES competitions (id),
  CONSTRAINT fk_instances_team FOREIGN KEY (team_id) REFERENCES teams (id),
  CONSTRAINT fk_instances_challenge FOREIGN KEY (challenge_id) REFERENCES challenges (id),
  CONSTRAINT fk_instances_starter FOREIGN KEY (started_by) REFERENCES users (id)
);

CREATE TABLE instance_containers (
  id           NUMBER(19)    NOT NULL,   -- one container within an instance
  instance_id  NUMBER(19)    NOT NULL,   -- FK: deploy unit
  image_id     NUMBER(19)    NOT NULL,   -- FK: which challenge_images template
  container_id VARCHAR2(128),            -- docker container id
  status       VARCHAR2(16)  NOT NULL,   -- creating | running | destroyed | failed
  CONSTRAINT pk_instance_containers PRIMARY KEY (id),
  CONSTRAINT fk_inst_containers_inst FOREIGN KEY (instance_id) REFERENCES instances (id),
  CONSTRAINT fk_instance_containers_image FOREIGN KEY (image_id) REFERENCES challenge_images (id)
);

-- Actual port mapping per running container: container_port -> host_port.
-- active_flag: 1 while the mapping is in use; set NULL on recycle to free host_port.
-- uk_cpm_host on (host_port, protocol, active_flag): at most one ACTIVE mapping per
-- host port; NULL (recycled) rows may repeat so history is kept.
CREATE TABLE container_port_mappings (
  id                    NUMBER(19)    NOT NULL,
  instance_container_id NUMBER(19)    NOT NULL,   -- FK: which instance_containers
  container_port        NUMBER(5)     NOT NULL,   -- port inside the container
  host_port             NUMBER(5)     NOT NULL,   -- mapped port on the host
  protocol              VARCHAR2(8)   NOT NULL,   -- tcp | udp
  active_flag           NUMBER(1),                -- 1 = in use; NULL = recycled (port freed)
  CONSTRAINT pk_container_port_mappings PRIMARY KEY (id),
  CONSTRAINT uk_cpm_host UNIQUE (host_port, protocol, active_flag),
  CONSTRAINT uk_cpm_container_port UNIQUE (instance_container_id, container_port, protocol),
  CONSTRAINT fk_cpm_container FOREIGN KEY (instance_container_id) REFERENCES instance_containers (id)
);

-- ===== Phase 2 [solve]: submissions =====

CREATE TABLE submissions (
  id             NUMBER(19)    NOT NULL,   -- wrong answers kept too (rate-limit / audit)
  competition_id NUMBER(19)    NOT NULL,
  team_id        NUMBER(19)    NOT NULL,
  user_id        NUMBER(19)    NOT NULL,   -- FK: submitter
  challenge_id   NUMBER(19)    NOT NULL,
  submitted_flag VARCHAR2(255),            -- masked in logs
  is_correct     NUMBER(1)     NOT NULL,   -- 0/1
  created_at     TIMESTAMP     NOT NULL,   -- exact server time
  CONSTRAINT pk_submissions PRIMARY KEY (id),
  CONSTRAINT fk_submissions_competition FOREIGN KEY (competition_id) REFERENCES competitions (id),
  CONSTRAINT fk_submissions_team FOREIGN KEY (team_id) REFERENCES teams (id),
  CONSTRAINT fk_submissions_user FOREIGN KEY (user_id) REFERENCES users (id),
  CONSTRAINT fk_submissions_challenge FOREIGN KEY (challenge_id) REFERENCES challenges (id)
);

-- Anti-cheat log: e.g. A team submits B team's dynamic flag (cross_team_flag).
CREATE TABLE cheat_logs (
  id                NUMBER(19)    NOT NULL,
  competition_id    NUMBER(19)    NOT NULL,   -- FK
  submitter_team_id NUMBER(19)    NOT NULL,   -- FK: who submitted
  owner_team_id     NUMBER(19),               -- FK: whose flag it really is (NULL if unknown)
  challenge_id      NUMBER(19)    NOT NULL,   -- FK
  submission_id     NUMBER(19),               -- FK: related submission
  cheat_type        VARCHAR2(16)  NOT NULL,   -- cross_team_flag | ...
  action_taken      VARCHAR2(16)  NOT NULL,   -- blocked | warned
  created_at        TIMESTAMP     NOT NULL,
  CONSTRAINT pk_cheat_logs PRIMARY KEY (id),
  CONSTRAINT fk_cheat_comp FOREIGN KEY (competition_id) REFERENCES competitions (id),
  CONSTRAINT fk_cheat_submitter FOREIGN KEY (submitter_team_id) REFERENCES teams (id),
  CONSTRAINT fk_cheat_owner FOREIGN KEY (owner_team_id) REFERENCES teams (id),
  CONSTRAINT fk_cheat_chal FOREIGN KEY (challenge_id) REFERENCES challenges (id),
  CONSTRAINT fk_cheat_submission FOREIGN KEY (submission_id) REFERENCES submissions (id)
);

-- ===== Phase 3 [rank]: score ledger (1 table) =====
-- duplicate solve / first-blood uniqueness: enforced by uk_score_ledger_idem
-- (idem_key is NULL for non-solve rows, so UNIQUE only pins solve & first-blood)
-- blood_rank records solve order (1/2/3/...) so blood_rules can compute bonus.

CREATE TABLE score_ledger (
  id             NUMBER(19)    NOT NULL,   -- one row per score change
  competition_id NUMBER(19)    NOT NULL,
  team_id        NUMBER(19)    NOT NULL,
  challenge_id   NUMBER(19),               -- FK (NULL for judge adjust)
  submission_id  NUMBER(19),               -- FK (NULL for judge adjust)
  score_type     VARCHAR2(24)  NOT NULL,   -- solve|first_blood|second_blood|third_blood|judge_adjust
  points         NUMBER(10,2)  NOT NULL,   -- actual points at solve time (can be negative)
  blood_rank     NUMBER(10),               -- solve order for blood reward (1/2/3...); NULL if not blood
  idem_key       VARCHAR2(128),            -- solve:{team_id}:{challenge_id} | first_blood:{challenge_id}
  reason         VARCHAR2(255),
  created_at     TIMESTAMP     NOT NULL,
  CONSTRAINT pk_score_ledger PRIMARY KEY (id),
  CONSTRAINT fk_score_ledger_competition FOREIGN KEY (competition_id) REFERENCES competitions (id),
  CONSTRAINT fk_score_ledger_team FOREIGN KEY (team_id) REFERENCES teams (id),
  CONSTRAINT fk_score_ledger_challenge FOREIGN KEY (challenge_id) REFERENCES challenges (id),
  CONSTRAINT fk_score_ledger_submission FOREIGN KEY (submission_id) REFERENCES submissions (id),
  CONSTRAINT uk_score_ledger_idem UNIQUE (competition_id, idem_key)
);

-- ===== Sequences (self-increment for id columns) =====

CREATE SEQUENCE seq_users                  START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE seq_roles                  START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE seq_permissions            START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE seq_competitions           START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE seq_blood_rules            START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE seq_teams                  START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE seq_team_invites           START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE seq_audit_logs             START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE seq_announcements          START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE seq_challenges             START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE seq_challenge_attachments  START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE seq_challenge_images       START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE seq_challenge_image_ports  START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE seq_writeups               START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE seq_instances              START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE seq_instance_containers    START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE seq_container_port_mappings START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE seq_submissions            START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE seq_cheat_logs             START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE seq_score_ledger           START WITH 1 INCREMENT BY 1 NOCACHE;

-- ===== Indexes (for the database build; delete before ER/Studio import) =====

-- ranking: total DESC -> last score time ASC -> team_id ASC
CREATE INDEX idx_score_ledger_rank ON score_ledger (competition_id, team_id, created_at);

-- submit rate-limit: 1 minute per team+challenge lookup
CREATE INDEX idx_submissions_rate ON submissions (team_id, challenge_id, created_at);
