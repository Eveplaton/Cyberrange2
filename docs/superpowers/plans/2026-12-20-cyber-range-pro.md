# cyber-range-pro 实现计划

> **面向 AI 代理的工作者：** 必需子技能：使用 subagent-driven-development（推荐）或 executing-plans 逐任务实现此计划。步骤使用复选框（`- [ ]`）语法来跟踪进度。

**目标：** 从零实现一个能通过《一阶段代码检查》7 个演示环节、且具备完整做题闭环与组队的 CTF/靶场平台。

**架构：** FastAPI 后端 + SQLAlchemy 2.0 + SQLite（23 表，对齐 `cyber_range_simple_oracle_v5.sql`），React 18 + TypeScript + Ant Design + Vite 前端，JWT Cookie 认证 + scrypt 密码哈希，集中式 RBAC 与队伍级资源鉴权，越权 403 全部落审计。

**技术栈：** Python 3.11+ / FastAPI / SQLAlchemy 2.0 / PyJWT / Pydantic v2 / pytest；React 18 / TS 5 / AntD 5+ / react-router-dom / Vite / Vitest。

**规格：** `docs/superpowers/specs/2026-12-20-cyber-range-pro-design.md`

## 全局约束

- 目录：`D:/ProjectLearning/cyber-range-pro/`（backend + src + targets + docs + deploy + README）。
- 后端入口：`backend/app/server.py` 暴露 `factory()`；运行 `uvicorn app.server:factory --factory`。
- 表名/字段名与 `cyber_range_simple_oracle_v5.sql` 逐字一致；SQLite 下 `TIMESTAMP` 一律存 Unix 秒整数。
- 统一响应 `{code, message, data}`；成功 `code=0`；业务错误 HTTP 状态码 + `{code:<http>, message:<中文>, data:null}`；用户名重名沿用课件约定 `HTTP 200 + code 1001`；缺必填参数由 Pydantic 触发、全局异常处理器统一转 422 + 缺失字段清单。
- 权限码：`user:manage` / `role:manage` / `contest:manage` / `audit:view` / `competition:manage:<id>`（`competition_id=0` 表全局角色）。
- 认证 Cookie 名 `cyber_token`；JWT 载荷 `{sub:str, ver:int, exp}`；密码 scrypt（n=16384,r=8,p=1）+ 16 字节随机盐，存 `盐:摘要`。
- 敏感信息绝不落明文/落日志：密码、Token、Flag、提交 flag 一律脱敏或哈希。
- 所有 protected 路由必须经 `deps.require_permission` 或 `contests._team_resource_or_403`，禁止路由内手写零散判断。
- 前端对后端接口以 `src/api.ts` 统一封装，字段名与后端 `schemas.py` 一致。
- 文案与账号：演示账号 `admin/admin12345`、`player_A/player123`（A 队）、`player_B/player123`（B 队）；赛事「新生赛」「校赛」。
- 每个任务完成后跑对应测试并 commit；commit 信息用 Conventional Commits 中文。

## 审查重点（Review Focus）

1. 用 `player_A` 的 Token 调 `POST /api/roles`、`PATCH /api/users/{id}/status` 等管理员接口，必须 403 且 `audit_logs` 落 `denied` 记录。
2. 用 `player_B` 的 Token 篡改 `team_id`/`submission_id`/`instance_id` 访问 A 队资源，必须 403 且落 `denied` 记录，且响应不泄露 A 队任何内容。
3. 缺必填参数（如建用户缺 `username`）必须 422 且返回具体缺失字段，不返回 500 或堆栈。
4. 用户表里两个相同明文密码的账号，`password_hash` 必须不同；审计日志快照里不得出现密码/Token/Flag 明文。
5. 已解出的题重复提交正确 flag 不重复计分（`score_ledger` 幂等）；未报名/被停用/未发布的题不可看、不可交、不可下载附件。
6. SQL 注入：用户名/标题等模糊搜索与任何查询都用参数化，禁止字符串拼接 SQL。
7. 停用账号后其旧 Token 立即失效（`token_version`），重新启用/重置密码后可登录。

---

### 任务 1：后端骨架与 23 表数据模型

**文件：**
- 创建：`backend/app/__init__.py`、`backend/app/config.py`、`backend/app/db.py`、`backend/app/models.py`
- 创建：`backend/requirements.txt`、`backend/pytest.ini`
- 测试：`backend/tests/conftest.py`、`backend/tests/test_models.py`

- [ ] **步骤 1：写失败测试** `test_models.py` 断言：`Base.metadata.tables` 含 23 个表名（`users`…`score_ledger`）；`User/Role/Competition/Challenge/ScoreLedger/TeamInvite` 等关键列存在且类型正确。
- [ ] **步骤 2：运行确认失败** `pytest backend/tests/test_models.py -q` → 报模块不存在。
- [ ] **步骤 3：实现** `config.py`（`Settings`：`database_url="sqlite:///cyber.db"`、`session_key`、`provider="fake"`、`target_host="127.0.0.1"`、`submit_min_interval=0`、`submit_max_fails=0`）；`db.py`（`Base`、`make_engine`、`SessionLocal`、`init_db` 建表）；`models.py` 23 张表（字段与 DDL 一致，`utcnow()` 返回 int）。`users` 增 `token_version`、`competitions` 增 `first_blood_bonus`（扩展字段，文档已说明）。
- [ ] **步骤 4：运行确认通过** 同步骤 2 命令 → PASS。
- [ ] **步骤 5：Commit** `feat: 后端骨架与 23 表数据模型`

### 任务 2：安全、依赖注入与 RBAC/审计核心

**文件：**
- 创建：`backend/app/security.py`、`backend/app/deps.py`、`backend/app/rbac.py`、`backend/app/audit.py`
- 测试：`backend/tests/test_security.py`、`backend/tests/test_models.py`（追加）

- [ ] **步骤 1：写失败测试** `test_security.py`：`hash_password` 两次调用密文不同、`verify_password` 正确/错误；`create_token`+`decode_token` 往返；`encrypt_flag`+`decrypt_flag` 往返；`mask_value` 脱敏。`rbac`：`require_permission` 无权限抛 403 且 `audit_logs` 增 `denied` 行。
- [ ] **步骤 2：运行确认失败** → 模块不存在。
- [ ] **步骤 3：实现** `security.py`（`hash_password`/`verify_password`/`create_token`/`decode_token`/`encrypt_flag`/`decrypt_flag`/`flag_hash`/`mask_value`）；`deps.py`（`current_user` 从 Cookie/Bearer 取 JWT、校验 `token_version` 与 `status`，失败 401）；`rbac.py`（权限常量、`user_permission_codes`、`has_permission`、`require_permission`、`require_competition_permission`、`has_competition_permission`、`user_registered_competition_ids`）；`audit.py`（`write` 不 commit、`_snapshot` 白名单脱敏截断、`install` 注册 `GET /api/audit-logs`）。
- [ ] **步骤 4：运行确认通过** → PASS。
- [ ] **步骤 5：Commit** `feat: 安全、RBAC 与审计核心`

### 任务 3：认证（注册/登录/退出/当前用户）

**文件：**
- 创建：`backend/app/schemas.py`（本任务先放认证相关）、`backend/app/auth.py`
- 测试：`backend/tests/test_auth.py`

- [ ] **步骤 1：写失败测试** `test_auth.py`：注册成功→登录成功返回 token 并设 Cookie；错密码 401；停用账号登录 401；`/me` 返回 `username` 与 `permissions`；退出后旧 token 访问 `/me` 401。
- [ ] **步骤 2：运行确认失败** → 路由不存在。
- [ ] **步骤 3：实现** `auth.py`：`POST /api/auth/register`（重名 `HTTP 200 + code 1001`）、`POST /api/auth/login`（别名 `/api/login`）、`GET /api/auth/me`、`POST /api/auth/logout`（`token_version` 自增）；登录/退出写审计。
- [ ] **步骤 4：运行确认通过** → PASS。
- [ ] **步骤 5：Commit** `feat: 认证（注册/登录/退出/me）`

### 任务 4：用户与角色管理（含跨角色越权）

**文件：**
- 创建：`backend/app/users.py`、`backend/app/roles.py`
- 测试：`backend/tests/test_users.py`、`backend/tests/test_roles.py`、`backend/tests/test_access_control.py`

- [ ] **步骤 1：写失败测试** 用户：列表/搜索、创建（重名 1001）、停用启用、重置密码、分配角色；角色：权限列表、角色列表/新建/删除（内置不可删）。`test_access_control.py`：`player_A` token 调 `POST /api/roles`、`PATCH /api/users/{id}/status`、`DELETE /api/users/{id}` → 403 且 `audit_logs` 落 `denied`。
- [ ] **步骤 2：运行确认失败** → 路由不存在。
- [ ] **步骤 3：实现** `users.py`（`GET /api/users?q=`、`POST /api/users`、`PATCH /api/users/{id}/status`、`POST /api/users/{id}/reset-password`、`PUT /api/users/{id}/roles`、`DELETE /api/users/{id}`，全部 `require_permission` 且写审计）；`roles.py`（`GET /api/permissions`、`GET/POST /api/roles`、`DELETE /api/roles/{id}`）。
- [ ] **步骤 4：运行确认通过** → PASS。
- [ ] **步骤 5：Commit** `feat: 用户与角色管理 + 跨角色越权拦截`

### 任务 5：幂等 seed（角色/权限/演示账号/赛事/题目）

**文件：**
- 创建：`backend/app/seed.py`
- 测试：`backend/tests/test_seed.py`

- [ ] **步骤 1：写失败测试** 运行 `seed()` 两次后：`admin`/`player_A`/`player_B` 各 1 条、角色 `admin`/`player`、全平台权限 4 条、赛事「新生赛」「校赛」、「校赛」内 3 道静态题 + 1 道动态题 + 1 条公告 + blood_rules 默认值；重复运行不报错、不重复插入。
- [ ] **步骤 2：运行确认失败** → 模块不存在。
- [ ] **步骤 3：实现** `seed.py` 幂等初始化：`ensure_global_permissions`、`admin` 角色绑全权限、`player` 角色、`admin`/`player_A`/`player_B` 账号、新生赛/校赛、`player_A` 与 `player_B` 在校赛各建 1 队、3 静态题（`static_flag` 存 `flag_hash`）+ 1 动态题（含 `challenge_images`）+ 附件、`blood_rules`、公告、`player_A` 一条解出提交 + `score_ledger` + 1 个 running 实例。
- [ ] **步骤 4：运行确认通过** → PASS。
- [ ] **步骤 5：Commit** `feat: 幂等 seed 演示数据`

### 任务 6：赛事、报名、组队与邀请码（含跨队伍越权）

**文件：**
- 创建：`backend/app/contests.py`
- 测试：`backend/tests/test_contests.py`、`backend/tests/test_teams.py`、`backend/tests/test_competition_permissions.py`

- [ ] **步骤 1：写失败测试** 赛事列表/详情（`can_manage`/`registered`）、创建/删除（`contest:manage`）；报名（建 1 人队队长）、`participation`；组队（队长建队/生成邀请码、队员凭码加入、过期/已用码 409/410、同场唯一）；名单管理（本场管理员添加/停用/移除）。`test_teams.py`：`player_B` 篡改 `team_id` 访问 A 队 → 403 + 审计；`player_B` 篡改 `submission_id` → 403；本场管理员不能报名本场。
- [ ] **步骤 2：运行确认失败** → 路由不存在。
- [ ] **步骤 3：实现** `contests.py`：赛事 CRUD、`register`/`participation`、`teams`（建队/邀请码/加入/退出/移除队员）、`participants` 名单管理、`GET …/teams/{team_id}`、`GET …/submissions/{sid}`、`GET …/instances/{iid}`；实现 `_team_resource_or_403(db, contest, team_id, user)`（本人/本队/本场管理员，否则 403 + 审计），并用于队伍/提交/实例详情。
- [ ] **步骤 4：运行确认通过** → PASS。
- [ ] **步骤 5：Commit** `feat: 赛事/报名/组队/邀请码 + 跨队伍越权拦截`

### 任务 7：题目、附件、提交判题与计分/排行榜

**文件：**
- 创建：`backend/app/challenges.py`、`backend/app/scoring.py`
- 测试：`backend/tests/test_challenges.py`、`backend/tests/test_scoring.py`

- [ ] **步骤 1：写失败测试** 题目列表（选手见已发布、管理员见全部）、创建/编辑/删除（本场管理员）、附件上传/列表/下载（未报名 403/404）；提交 flag：正确→计分（动态分衰减 + 一血 + blood_rules）、错误→提示、重复正确→不重复计分、未报名/未发布/被停用→403；排行榜按总分降序。
- [ ] **步骤 2：运行确认失败** → 路由不存在。
- [ ] **步骤 3：实现** `challenges.py`（题目 CRUD、`is_published`、附件、`POST …/challenges/{cid}/submit` 判题：`EXACT`/`CASE_INSENSITIVE`/`REGEX`，`flag_hash` 比对，写 `submissions`）；`scoring.py`（`score_ledger` 幂等写入、动态分计算、血奖套用 `blood_rules`、`GET /api/contests/{id}/scoreboard` 含暗色冻结判定）。
- [ ] **步骤 4：运行确认通过** → PASS。
- [ ] **步骤 5：Commit** `feat: 题目/附件/提交判题与计分排行榜`

### 任务 8：动态实例（fake 提供器）与反作弊

**文件：**
- 创建：`backend/app/instances.py`（含 provider 抽象）
- 测试：`backend/tests/test_instances.py`

- [ ] **步骤 1：写失败测试** 动态题启动实例→查询→停止→重置（重签发 flag）；每队每题最多 1 个 running；`player_B` 篡改 `instance_id` 访问 A 队实例 403 + 审计；A 队提交 B 队动态 flag → 判 `cross_team_flag` 并写 `cheat_logs`。
- [ ] **步骤 2：运行确认失败** → 路由不存在。
- [ ] **步骤 3：实现** `instances.py`：provider 接口（`fake` 内存模拟 / `docker` 占位，本机不验证）、实例生命周期、签名访问地址 `/e/{cid}/t/{tid}/c{chid}/`；提交判题时校验动态 flag 归属，跨队则 `cheat_logs` + 拒绝。
- [ ] **步骤 4：运行确认通过** → PASS。
- [ ] **步骤 5：Commit** `feat: 动态实例 fake 提供器与反作弊`

### 任务 9：公告与 WriteUp

**文件：**
- 创建：`backend/app/announcements.py`、`backend/app/writeups.py`
- 测试：`backend/tests/test_announcements.py`、`backend/tests/test_writeups.py`

- [ ] **步骤 1：写失败测试** 公告：管理员 CRUD、选手可见；WriteUp：解出后可提交、作者/队伍记录、未解出不可提交。
- [ ] **步骤 2：运行确认失败** → 路由不存在。
- [ ] **步骤 3：实现** `announcements.py`（`GET/POST/PATCH/DELETE /api/contests/{id}/announcements`）；`writeups.py`（`GET/POST /api/contests/{id}/challenges/{cid}/writeups`）。
- [ ] **步骤 4：运行确认通过** → PASS。
- [ ] **步骤 5：Commit** `feat: 公告与 WriteUp`

### 任务 10：健康检查、应用工厂与全局异常处理

**文件：**
- 创建：`backend/app/main.py`、`backend/app/health.py`、`backend/app/server.py`
- 测试：`backend/tests/test_health.py`、`backend/tests/test_bootstrap.py`

- [ ] **步骤 1：写失败测试** `GET /health` 返回 `status=ok` 且真实 `SELECT 1` 探 DB；全局 404/405/422/500 响应体为统一信封；应用工厂 `factory()` 启动后 `TestClient` 可用、seed 已跑。
- [ ] **步骤 2：运行确认失败** → 路由不存在。
- [ ] **步骤 3：实现** `health.py`（`GET /health` 探 DB）；`main.py`（`create_app`：建表、`seed`、统一异常处理器、装配全部路由、挂 `app.state.session_key`/`sessions`）；`server.py`（`factory = create_app`）。
- [ ] **步骤 4：运行确认通过** → PASS。
- [ ] **步骤 5：Commit** `feat: 健康检查与应用工厂`

### 任务 11：前端骨架、登录态与首页/登录/注册

**文件：**
- 创建：`index.html`、`package.json`、`vite.config.ts`、`tsconfig.json`、`src/main.tsx`、`src/api.ts`、`src/auth-context.ts`、`src/App.tsx`、`src/theme.css`、`src/pages/Home.tsx`、`src/pages/auth.tsx`

- [ ] **步骤 1：** `npm install`（react/react-dom/react-router-dom/antd/@ant-design/icons/vite/typescript/vitest 等）并配置 Vite 代理 `/api`、`/e` 到 `127.0.0.1:8000`。
- [ ] **步骤 2：实现** 认证上下文（`me()` 拉取登录态、`login/logout/register`）、`api.ts`（fetch 封装 + 统一错误提示）、`App.tsx`（路由 + 顶部导航 + 账号菜单）、`Home`/`auth`（登录/注册/忘记密码提示）。
- [ ] **步骤 3：验证** `npm run build`（`tsc --noEmit` + `vite build`）通过。
- [ ] **步骤 4：Commit** `feat: 前端骨架与认证页`

### 任务 12：赛事列表、赛事详情与参赛区（做题闭环 UI）

**文件：**
- 创建：`src/pages/ContestList.tsx`、`src/pages/Contest.tsx`、`src/pages/Play.tsx`、`src/components/Scoreboard.tsx`、`src/components/ChallengePanel.tsx`、`src/components/TeamPanel.tsx`

- [ ] **步骤 1：实现** 赛事列表（卡片/创建/报名/进入）、赛事详情（概览/题目/排行榜/公告/队伍/WriteUp Tab）、参赛区（题目列表 + 详情 + 附件下载 + 提交 flag + 我的实例 + 排行榜）、组队面板（建队/邀请码/加入）。
- [ ] **步骤 2：验证** `npm run build` 通过。
- [ ] **步骤 3：Commit** `feat: 赛事与参赛区做题闭环 UI`

### 任务 13：后台管理（用户/角色/审计/赛事管理）

**文件：**
- 创建：`src/pages/Admin.tsx`、`src/pages/ContestManage.tsx`、`src/components/ParticipantManager.tsx`

- [ ] **步骤 1：实现** `Admin.tsx`（用户管理：列表/搜索/创建/停用启用/重置密码/分配角色；角色管理：新建/删除；操作审计 Tab）；`ContestManage.tsx`（有权限赛事切换 + 名单管理）；`ParticipantManager.tsx`（本场名单添加/停用/移除，详情页与赛事管理页共用）。
- [ ] **步骤 2：验证** `npm run build` 通过。
- [ ] **步骤 3：Commit** `feat: 后台管理与名单管理 UI`

### 任务 14：基础靶标容器与部署件

**文件：**
- 创建：`targets/Dockerfile`、`targets/docker-compose.yml`、`targets/app/server.py`、`targets/README.md`、`deploy/start.sh`、`deploy/cyber-range.service`

- [ ] **步骤 1：实现** 基础靶标：独立 bridge 网络、非 root、仅映射 `8080→8000`，`server.py` 提供 `/`（200）与 `/flag`；`targets/README.md` 写清 `docker compose up -d --build`、`docker network inspect`、`curl http://127.0.0.1:8080/` 验证命令与隔离说明；`deploy/` 常驻脚本。
- [ ] **步骤 2：验证** 静态检查 compose 语法（`docker compose config` 若可用，否则人工审阅 YAML）；Python `server.py` 可用 `python targets/app/server.py` 起一个本地等价服务自测 `/` 与 `/flag`。
- [ ] **步骤 3：Commit** `feat: 基础靶标容器与部署件`

### 任务 15：README、文档与端到端演示脚本

**文件：**
- 创建：`README.md`、`docs/API文档.md`、`docs/演示指南映射.md`、`docs/cyber_range_simple_oracle_v5.sql`（副本）、`docs/demo_check.py`（端到端脚本）
- 测试：`backend/tests/test_e2e_demo.py`（或脚本化）

- [ ] **步骤 1：实现** `README.md`（快速开始、演示账号、权限模型、接口清单、已知限制）；API 文档；7 环节↔接口/源码映射；SQL 副本。
- [ ] **步骤 2：实现** 端到端演示脚本：启动后端，用 `httpx` 按 7 环节顺序断言（health→注册/登录→组队→双场景 403→缺参 422→查用户表密码哈希→查审计 denied→排行榜/做题闭环），打印每环节 PASS/FAIL。
- [ ] **步骤 3：验证** `python backend/app/../docs/demo_check.py` 全部 PASS；`pytest backend/tests -q` 全绿；`npm run build` 通过。
- [ ] **步骤 4：Commit** `docs: README/API/演示脚本与端到端验证`

---

## 接口契约速查（前端与测试统一依据）

- 响应：`{code, message, data}`；成功 `code=0`；重名 `200 + code 1001`；越权 `403 + {code:403,...}`；未认证 `401`；缺参 `422`（`detail` 含缺失字段）。
- 登录响应 `data`：`{token, user:{id, username, status}}`；`/me` 的 `data`：`{id, username, status, permissions:[code…], roles:[{id, code, name}]}`。
- 用户列表项：`{id, username, status, created_at}`；`GET /api/contests` 项：`{id, title, status, start_at, end_at, can_manage, registered, participant_status}`。
- 题目项：`{id, title, category, difficulty, score(当前分), solved(是否已解), is_dynamic, is_published}`；提交返回：`{verdict: correct|incorrect|already_solved|rate_limited}`。
- 排行榜项：`{rank, team_id, team_name, total_score, solved_count, last_solve_at}`。
- 实例项：`{id, status, access_url, expires_at, dynamic_flag(仅本队/管理员)}`。
