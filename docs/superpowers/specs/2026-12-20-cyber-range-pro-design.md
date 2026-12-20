# 网络靶场 / CTF 平台（cyber-range-pro）设计文档

日期：2026-12-20
状态：待批准
范围：一个能通过《一阶段代码检查与系统演示指南》7 个演示环节、并具备完整做题闭环的 CTF/靶场平台。

---

## 1. 意图与背景

这是一门课程（网络靶场基础运维开发）的小组项目。验收不是"功能越多越好"，而是《一阶段代码检查与系统演示指南》（`teach.ev11ccatt.org/1`）里的 7 个线下演示环节（合计 50 分），外加"要有做题模块、功能齐全"。

7 个演示环节逐条对应为：

1. 健康检查与联通性（`GET /health` 真实探测数据库）。
2. 注册/登录、**组队（建队 / 邀请码加入）**、权限管理前端演示。
3. 访问控制与越权防护**双场景**：跨角色越权（普通选手 Token 调管理员高危接口 → 403）、跨队伍越权（篡改 `team_id` / `submission_id` / `instance_id` → 403）。
4. 指定业务接口验证与代码定位：正常传参 + 缺必填参数 → 约定状态码与缺失字段提示，评委抽接口定位源码。
5. 密码哈希存储与越权审计落库核验：密文非明文/非无盐 MD5；越权拒绝准确落库且日志无敏感信息。
6. 宿主机访问基础靶标服务通道验证：`docker network inspect` + 映射端口访问靶标服务正常响应。
7. 评委随机抽查：鉴权层、越权防篡改、Token 重放、事务一致性、SQL 注入、日志脱敏等。

**为什么重做**：现有 `Cyberrange/` 技术栈与 23 表模型是对的，但经历过"删掉做题闭环又加回"的反复，组队仍是"个人赛自动 1 人队"、没有邀请码流程，前端与后端有不一致与累积 bug。目标是一个**干净、自洽、可验证**的新工程，而不是在老代码上打补丁。

## 2. 目标 / 非目标 / 反目标

**目标**
- 7 个演示环节全部可稳定、可复现地跑通，越权 403 与审计落库真实发生在后端。
- 完整做题闭环：赛事 → 报名/组队 → 题目列表（分类/难度过滤）→ 题目详情（描述 + 附件下载）→ 提交 flag 判题 → 动态分 / 一血 / 血奖 → 排行榜（含暗色冻结）→ WriteUp。
- 组队：队长建队、生成邀请码、队员用邀请码加入、退出队伍、队长/队员角色。
- 23 张表全部接上真实业务（见 §5）。
- 代码分层清晰，评委追问时能快速定位（鉴权中间件 / 路由处理函数 / 数据访问 / 安全编码）。

**非目标（本阶段）**
- 管理员上传 Docker 镜像做动态题的完整编排（按用户要求"暂时搁置"）；相关表仍建出并由 `fake` 提供器驱动一个可测试的生命周期（见 §5.4）。
- AWD 攻防、态势大屏、KVM/noVNC、公网多机编排。

**反目标（做了反而算失败）**
- 敏感信息泄露：密码、Token、Flag 明文落库或落日志、进审计快照。
- 越权检查靠前端隐藏按钮而非后端强制。
- 静默失败 / 吞异常 / 给攻击者返回堆栈。
- 界面复杂到演示时找不到入口。

## 3. 约束

- 数据库：使用用户提供的 `cyber_range_simple_oracle_v5.sql`（23 表），转 SQLite（用户明确"可以转成 sqlite"）。表名/字段名与 DDL 一致；`NUMBER→Integer/Float`、`VARCHAR2→String`、`CLOB→Text`、`TIMESTAMP→Integer(Unix 秒)`。数据访问层全部走 SQLAlchemy（dialect 无关），若现场需贴合指南里的 PostgreSQL，只需改 `DATABASE_URL` + 一处建表方言，业务代码零改动。环节 5 的"查库"用 DBeaver/DataGrip/sqlite3 CLI 均可——指南自身列的工具就是"DBeaver / DataGrip / psql"，其中 DBeaver/DataGrip 原生支持 SQLite，不影响该环节 10 分考核。
- 工程文件布局沿用 `Cyberrange/`：`backend/app/`（FastAPI + SQLAlchemy 2.0 + SQLite）+ `src/`（React + TS + AntD + Vite）+ `targets/` + `docs/` + `deploy/`。
- 认证：JWT（httpOnly Cookie + `Authorization: Bearer`），密码 scrypt 加盐哈希，`token_version` 支持退出/改密/停用后旧 Token 立即失效。
- 本机无 Docker：`targets/` 与 Docker 提供器交付为代码 + 脚本 + 文档，无法在本机真实跑容器；其余全部在本机用 pytest / tsc / vite build / 真实 HTTP 请求验证。
- 演示账号与"新生赛/校赛"场景沿用课件语义（`admin` / 小A `lin` / 普通用户 `office-demo` / A 队 `player_A` / B 队 `player_B`）。

## 4. 实现方案（考虑过哪些方式）

**方案 A（采用）：新建独立目录 `cyber-range-pro/`，从零重写，沿用 Cyberrange 布局。**
- 优点：干净、无历史包袱、每处权限/审计/校验都是新写的一致模式；旧工程保留作参考。
- 缺点：工程量最大。

**方案 B：在现有 `Cyberrange/` 原地重构。**
- 优点：复用已有可用的 RBAC/审计/安全代码。
- 缺点：git 历史与脏工作区说明它经历过反复，重构容易踩到隐藏耦合；且用户明确说"不要像 Cyberrange 一样有缺点和 bug"，原地改造难以证明"干净"。

**方案 C：直接套 CTFd 二次开发。**
- 优点：功能全。
- 缺点：CTFd 是 Flask + 自己的模型，与"用你给的 23 表 SQL"矛盾；二次开发改数据模型成本高、演示时难以向评委讲清"自己实现了鉴权/审计"，不符合课程考核意图。

**结论：方案 A。** 借鉴 CTFd 的好的产品设计（报名→组队→题目→提交→排行榜→WriteUp 的流程、队伍邀请码、分数榜），但数据模型严格用给定的 23 表、鉴权/审计自实现，界面更简洁。

## 5. 数据模型：23 张表如何全部"有作用"

表名/字段与 `cyber_range_simple_oracle_v5.sql` 一致；SQLite 通过 SQLAlchemy 建表。扩展两个字段（在文档中显式说明，均不破坏 DDL 语义）：`users.token_version`（会话版本号）、`competitions.first_blood_bonus`（一血奖励分的便捷承载，`blood_rules` 仍是详细规则来源）。

| 分组 | 表 | 业务用途 |
|---|---|---|
| RBAC | `users` | 账号、`status`(active/ban)、`password_hash`(scrypt 盐:摘要)、`token_version` |
| | `roles` | 内置 `admin`/`player` + 自定义角色 |
| | `permissions` | 全平台权限码 + 赛事级 `competition:manage:<id>` |
| | `user_roles` | 用户-角色，`competition_id=0` 全局 / `>0` 限定本场；记录 `granted_by/granted_at` |
| | `role_permissions` | 角色-权限多对多 |
| 赛事 | `competitions` | 赛事（起止时间、`status`、暂停、暗色模式、一血分） |
| | `blood_rules` | 血奖规则（rank 区间 + fixed/ratio），计分时按 `blood_rank` 套用 |
| 队伍 | `teams` | 队（名在同场唯一、`status`、隔离网络名/网段） |
| | `team_members` | 队员（`captain`/`member`） |
| | `team_invites` | 邀请码（`code` 唯一、`expires_at` 过期、`used_by/used_at` 防复用） |
| 日志 | `audit_logs` | 敏感操作 + 越权 403，快照脱敏 |
| 公告 | `announcements` | 赛事公告（管理员 CRUD，选手可见） |
| 题目 | `challenges` | 题目（`category`/`difficulty`/`is_dynamic`/`static_flag` 哈希/`initial_score`/`decay_step`/`low_rate`/`flag_check_mode`/`is_published`） |
| | `challenge_attachments` | 附件下载（`file_hash` 校验完整性） |
| | `challenge_images` | 动态题镜像模板（fake 提供器下仍被实例生命周期使用） |
| | `challenge_image_ports` | 镜像暴露端口模板 |
| | `writeups` | 解题报告（解出后可提交，正文/作者/队伍） |
| 实例 | `instances` | 动态实例（每队每题最多 1 个运行中，`dynamic_flag` 按队签发、明文不落库） |
| | `instance_containers` | 实例内容器（`container_id`/`ip_address`） |
| | `container_port_mappings` | 容器端口→宿主端口映射，`active_flag` 回收释放（基础靶标通道演示也用它登记） |
| 提交 | `submissions` | 提交记录（错答也留，供限流/审计） |
| | `cheat_logs` | 反作弊：A 队提交 B 队动态 flag（`cross_team_flag`）→ 拦截并记录 |
| 排名 | `score_ledger` | 积分流水，`(competition_id, idem_key)` 唯一保证同队同题只记一次分 |

### 5.1 密码与 Flag 存储
- 密码：`scrypt`（n=16384, r=8, p=1）+ 每用户随机 16 字节盐，存 `盐:摘要`，常量时间比较。相同明文 → 不同盐 → 不同密文（正面回答 Q7）。
- 静态 flag：不存明文，存 `sha256(session_key + flag)` 摘要；提交时同样方式比对。任何响应不返回 flag。
- 动态 flag：按队签发，存 `security.encrypt_flag` 的密文；提交记录只存脱敏值 `mask_value`。

### 5.2 权限模型
- 全平台权限：`user:manage`、`role:manage`、`contest:manage`、`audit:view`。
- 赛事级权限：`competition:manage:<id>`，创建比赛时自动生成对应权限行。
- 判定统一在 `deps.require_permission`（角色级）与 `contests._team_resource_or_403`（队伍级）完成；权限每次请求实时从库计算（回收即时生效，回答 Q3）。

### 5.3 组队
- 报名即建 1 人队（队长）；队长生成邀请码，队员凭码加入（校验同场唯一、未报名、码有效未过期未使用）。
- 邀请码复用一个 `team_invites` 行，`used_by/used_at` 记录使用；已用/过期 → 409/410（贴合 DDL 注释语义）。
- 退出队伍：队长退出需先移交/解散，队员退出直接移除；队长可移除队员。

### 5.4 动态实例（docker 搁置，但表不闲置）
- 提供器抽象：`PROVIDER=fake`（内存模拟，本机可跑、可测试，访问地址经签名网关指到基础靶标）或 `PROVIDER=docker`（部署时启用，代码就位但本机不验证）。
- 实例生命周期：启动/查询/停止/重置（重置重签发 flag）；每队每题最多 1 个运行中实例。
- 跨队越权演示：`player_B` 篡改 `instance_id` 访问 A 队实例 → 403 + 审计。
- 基础靶标：`targets/` 独立容器（独立 bridge 网络、非 root、仅映射 1 个宿主端口），其"宿主→容器"通道在 `container_port_mappings` 登记，服务演示环节 6。

## 6. 后端结构（FastAPI）

统一响应 `{code, message, data}`；成功 `code=0`；业务错误用 HTTP 状态码 + `{code: <http>, message: 中文, data: null}`；重名沿用课件约定 `HTTP 200 + code 1001`。缺必填参数由 Pydantic 校验 → FastAPI 全局异常处理器统一返回 422 + 缺失字段清单（回答 Q4）。

模块：
- `main.py`：应用工厂、统一错误响应、装配路由、启动时幂等 `seed`。
- `config.py` / `db.py` / `models.py` / `schemas.py` / `security.py` / `deps.py` / `rbac.py` / `audit.py`
- `auth.py`（注册/登录/me/退出）、`users.py`、`roles.py`、`contests.py`（赛事/报名/组队/邀请码/名单）、`challenges.py`（题目/附件/提交/实例）、`scoring.py`（排行榜/血奖）、`announcements.py`、`writeups.py`、`health.py`、`seed.py`、`server.py`。

**关键接口**（示意，实现时细化）：

| 方法/路径 | 说明 |
|---|---|
| `GET /health` | 真实探测 DB 连通性，返回状态 |
| `POST /api/auth/register` `POST /api/auth/login` `GET /api/auth/me` `POST /api/auth/logout` | 认证 |
| `GET /api/users` `POST /api/users` `PATCH /api/users/{id}/status` `POST /api/users/{id}/reset-password` `PUT /api/users/{id}/roles` | 用户管理（`user:manage`/`role:manage`） |
| `GET /api/permissions` `GET/POST /api/roles` `DELETE /api/roles/{id}` | 角色/权限（`role:manage`） |
| `GET/POST /api/contests` `GET /api/contests/{id}` `DELETE /api/contests/{id}` | 赛事（`contest:manage`） |
| `POST /api/contests/{id}/register` `GET /api/contests/{id}/participation` | 报名 |
| `POST /api/contests/{id}/teams` `POST /api/contests/{id}/teams/{team_id}/invites` `POST /api/contests/{id}/join` | 组队/邀请码 |
| `GET /api/contests/{id}/participants` `POST …/participants` `DELETE …/participants/{uid}` `PATCH …/participants/{uid}/status` | 名单管理（本场管理员） |
| `GET /api/contests/{id}/challenges` `POST …/challenges` `GET/PATCH/DELETE …/challenges/{cid}` | 题目（本场管理员建/改/删） |
| `POST …/challenges/{cid}/submit` | 提交 flag 判题 |
| `POST …/challenges/{cid}/instances` `GET/DELETE …/instance` | 动态实例（fake/docker） |
| `GET /api/contests/{id}/scoreboard` | 排行榜 |
| `GET/POST /api/contests/{id}/announcements` | 公告 |
| `GET/POST /api/contests/{id}/challenges/{cid}/writeups` | WriteUp |
| `GET /api/contests/{id}/teams/{team_id}` `GET …/submissions/{sid}` `GET …/instances/{iid}` | 队伍/提交/实例详情（本人/本队/本场管理员，否则 403+审计） |
| `GET /api/audit-logs` | 审计日志（`audit:view`） |

## 7. 前端结构（React + TS + AntD，简洁）

- `App.tsx`：路由 + 顶部导航（首页 / 赛事 / 赛事管理 / 后台）+ 账号菜单（当前用户 / 退出）。
- `api.ts` / `auth-context.ts`：fetch 封装（Cookie、统一错误提示）、登录态上下文。
- 页面：`Home`、`Login/Register`、`ContestList`（列表/创建/报名/进入）、`Contest`（详情：概览/题目/排行榜/公告/队伍/WriteUp/管理 Tab）、`Play`（参赛区：题目列表 + 详情 + 提交 + 我的实例 + 排行榜）、`Admin`（用户/角色/操作审计/赛事管理）。
- 组件：`Scoreboard`、`ChallengePanel`、`ParticipantManager`、`TeamPanel`。
- 视觉：AntD 默认浅色主题 + 少量品牌色；不堆砌动画；演示路径一眼可见。

## 8. 安全编码要点（对应追问 Q1–Q12）

- 401 与 403 区分：401 = 未认证/凭证失效（`deps.current_user`）；403 = 已认证但无权限（`require_permission` / `_team_resource_or_403`）。
- 越权防篡改：所有资源型接口按"本人/本队/本场管理员"判定，`team_id`/`submission_id`/`instance_id` 一律从对象归属反查，不信任前端传来的归属。
- Token 重放：`token_version` 随退出/改密/停用自增。
- 事务：多表写入在同一 `Session` 内，异常统一回滚；审计写入与业务提交同事务（越权拒绝单独 `commit` 保证落库）。
- SQL 注入：全部走 SQLAlchemy 参数化；模糊搜索用参数化 `LIKE`。
- 日志脱敏：审计快照经白名单序列化 + 截断，绝不含密码/Token/Flag。

## 9. 测试与验证策略

- 后端 pytest：覆盖认证、RBAC、双场景越权（跨角色/跨队伍均 403 且落审计）、缺参 422、组队/邀请码、题目/提交/计分/血奖/排行榜、公告/WriteUp、健康检查、23 表建表与实体用途。
- 前端：`tsc --noEmit` + `vite build`；关键格式化逻辑 Vitest。
- 端到端：启动后端 + 前端，用脚本逐条走 7 个演示环节（真实 HTTP 请求断言状态码与响应）。
- Docker：`targets/` 的 compose/脚本/README 就位，本机不执行（无 Docker），文档给出验证命令。

## 10. 交付物与验收

- 新目录 `cyber-range-pro/`（backend + src + targets + docs + deploy + README）。
- README：快速开始、演示账号、7 环节演示脚本、权限模型、接口清单、已知限制。
- `docs/`：`cyber_range_simple_oracle_v5.sql` 副本、API 文档、演示指南映射。
- 验收：7 环节全通过 + 后端 pytest 全绿 + 前端 build 成功。

## 11. 留给建造者决定（非用户决策）

- 具体接口的请求/响应字段命名与分页参数。
- 前端组件拆分与样式细节。
- 血奖规则在 seed 中的默认值。
- fake 提供器的实现细节（实例状态机、访问地址格式）。
- 未覆盖的追问（Q10 缓存探测、Q12 隔离细节）在文档/代码注释中的呈现方式。
