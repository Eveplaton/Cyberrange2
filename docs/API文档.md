# API 文档

统一响应信封：成功 `{code: 0, message, data}`；业务错误 HTTP 状态码 + `{code:<http>, message:<中文>, data:null}`；用户名/队名/角色代码重复 `HTTP 200 + code 1001`；缺必填参数 `422`（`message` 含缺失字段）。

## 认证

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/auth/register` | 注册（body `{username, password}`；重名 200+1001） |
| POST | `/api/auth/login` | 登录（设置 Cookie，返回 `{token, user}`） |
| GET | `/api/auth/me` | 当前用户（含 `permissions`、`roles`） |
| POST | `/api/auth/logout` | 退出（`token_version` 自增，旧 Token 立即失效） |

## 用户与角色

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/users?q=` | user:manage | 列表/搜索 |
| POST | `/api/users` | user:manage | 创建（重名 1001） |
| PATCH | `/api/users/{id}/status` | user:manage | 停用/启用（自增 token_version） |
| POST | `/api/users/{id}/reset-password` | user:manage | 重置密码 |
| GET | `/api/users/{id}/roles` | role:manage | 查询用户全局角色 |
| PUT | `/api/users/{id}/roles` | role:manage | 分配角色（替换全局角色） |
| DELETE | `/api/users/{id}` | user:manage | 删除（级联清理） |
| GET | `/api/permissions` | 登录即可 | 权限列表 |
| GET | `/api/roles` | 登录即可 | 角色列表 |
| POST | `/api/roles` | role:manage | 新建角色 |
| DELETE | `/api/roles/{id}` | role:manage | 删除（内置 admin/player 409） |

## 赛事与组队

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/api/contests` | 登录 | 赛事列表（`can_manage`/`registered`） |
| GET | `/api/contests/{id}` | 登录 | 详情 |
| POST | `/api/contests` | contest:manage | 创建（自动生成赛事级权限） |
| DELETE | `/api/contests/{id}` | contest:manage | 删除（级联） |
| POST | `/api/contests/{id}/register` | 登录 | 报名（建 1 人队；管理员 409） |
| GET | `/api/contests/{id}/participation` | 登录 | 我的报名状态 |
| POST | `/api/contests/{id}/teams` | 登录 | 建队/改队名（单人队） |
| POST | `/api/contests/{id}/teams/{tid}/invites` | 队长 | 生成邀请码 |
| POST | `/api/contests/{id}/join` | 登录 | 邀请码加入（body `{code}`；过期 410/已用 409） |
| POST | `/api/contests/{id}/teams/{tid}/leave` | 队员 | 退出/解散 |
| GET | `/api/contests/{id}/participants` | 本场管理 | 名单（本场独立编号） |
| POST | `/api/contests/{id}/participants` | 本场管理 | 按用户名添加 |
| DELETE | `/api/contests/{id}/participants/{uid}` | 本场管理 | 移出 |
| PATCH | `/api/contests/{id}/participants/{uid}/status` | 本场管理 | 停用/启用 |

## 题目、做题与实例

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/contests/{id}/challenges` | 题目列表（选手见已发布，管理员见全部） |
| GET | `/api/contests/{id}/challenges/{cid}` | 题目详情（含附件） |
| POST | `/api/contests/{id}/challenges` | 创建（本场管理员） |
| PATCH | `/api/contests/{id}/challenges/{cid}` | 编辑 |
| DELETE | `/api/contests/{id}/challenges/{cid}` | 删除 |
| POST | `/api/contests/{id}/challenges/{cid}/submit` | 提交 Flag → `{verdict}` |
| GET/POST | `…/challenges/{cid}/attachments` | 附件列表/上传 |
| GET | `/api/contests/{id}/attachments/{aid}/download` | 下载附件 |
| POST | `…/challenges/{cid}/instances` | 启动动态实例 |
| GET/DELETE | `…/challenges/{cid}/instance` | 查询/停止我的实例 |
| POST | `…/challenges/{cid}/instance/reset` | 重置（重签发 flag） |
| GET | `/api/contests/{id}/instances/{iid}` | 实例详情（跨队 403） |
| GET/POST | `…/challenges/{cid}/writeups` | WriteUp 列表/提交（需已解出） |

## 排行榜 / 公告 / 审计 / 健康

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/contests/{id}/scoreboard` | 排行榜 `{dark, list}` |
| GET/POST/PATCH/DELETE | `/api/contests/{id}/announcements[/{aid}]` | 公告 |
| GET | `/api/audit-logs?limit=` | 操作审计（audit:view） |
| GET | `/health` | 健康检查（真实探测数据库） |
