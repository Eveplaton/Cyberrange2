# 网络靶场 · cyber-range-pro

一个能通过《一阶段代码检查与系统演示指南》7 个演示环节、具备完整做题闭环与组队功能的 CTF 平台。数据模型对齐 `cyber_range_simple_oracle_v5.sql`（23 张表，转 SQLite），23 张表全部接入真实业务。

- **做题模块**：静态题（Flag + 附件）与动态题（fake 提供器实例 + 独立 flag），提交判题、动态分衰减、血奖、排行榜。
- **访问控制**：RBAC 全平台权限 + 赛事级权限；跨角色 / 跨队伍越权统一返回 403 并落审计。
- **组队**：报名即建 1 人队，队长建队/改名、生成邀请码，队员凭码加入、退出。
- **审计**：敏感操作与越权拒绝落 `audit_logs`，快照脱敏、绝不记录密码/Token/Flag。
- **基础靶标**：独立网络隔离的 `targets/` 容器，供宿主机通道验证。

## 技术栈

| 层 | 技术 |
|---|---|
| 前端 | React 18 + TypeScript + Ant Design + Vite + react-router-dom |
| 后端 | Python + FastAPI + SQLAlchemy 2.0 + SQLite |
| 认证 | JWT（httpOnly Cookie `cyber_token` + Bearer），scrypt 加盐哈希，`token_version` 会话失效 |

## 目录结构

```
cyber-range-pro/
├─ backend/
│  ├─ app/            # config / db / models(23表) / security / deps / rbac / audit
│  │                  # auth / users / roles / contests / challenges / scoring
│  │                  # instances / announcements / writeups / health / seed / server
│  ├─ tests/          # pytest（86 项）
│  ├─ requirements.txt
│  └─ pytest.ini
├─ src/               # 前端源码（api / auth-context / App / pages / components）
├─ targets/           # 基础靶标容器（Dockerfile + docker-compose + server.py）
├─ docs/              # API 文档、演示指南映射、demo_check.py、v5 SQL
├─ deploy/            # systemd unit 与启动脚本
├─ index.html  vite.config.ts  tsconfig.json  package.json
└─ README.md
```

## 快速开始

### 1. 后端

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

export SESSION_KEY="$(openssl rand -hex 32)"          # 固定一个长随机串，seed 后不要改
python -m uvicorn app.server:factory --factory --host 127.0.0.1 --port 8000
```

`app.server:factory` 启动时会幂等建表并 seed 演示数据（无需单独执行 seed）。

### 2. 前端（仓库根目录）

```bash
npm install
npm run dev                        # 打开 http://127.0.0.1:5173
```

### 3. 基础靶标（演示环节 6，需 Docker）

```bash
cd targets
docker compose up -d --build
curl -i http://127.0.0.1:8080/     # 200
```

## 演示账号

| 账号 | 密码 | 说明 |
|---|---|---|
| `admin` | `admin12345` | 管理员（全平台权限） |
| `player_A` | `player123` | A 队选手（已解 1 题 + 1 个运行中动态实例，用于跨队伍越权演示） |
| `player_B` | `player123` | B 队选手（另一支队伍） |

seed 还会创建「新生赛」（draft）、「校赛」（running，3 道静态题 + 1 道动态题 + 公告 + 血奖规则）。

## 端到端演示检查

```bash
python docs/demo_check.py          # 按 7 环节顺序走真实 HTTP 请求，输出每环节 PASS/FAIL
```

7 个环节与验收要点见 `docs/演示指南映射.md`。

## 权限模型

- 全平台权限：`user:manage`（管理用户）、`role:manage`（管理角色）、`contest:manage`（管理赛事）、`audit:view`（查看审计）。
- 赛事级权限：`competition:manage:<比赛id>`，创建比赛时自动生成，仅供该场管理员使用。
- `user_roles.competition_id = 0` 表示全局角色，`>0` 表示限定本场。
- 权限每次请求从库实时计算，回收即时生效；越权拒绝统一 403 + 落审计。

## 测试

```bash
# 后端（仓库根目录）
.venv/Scripts/python -m pytest backend/tests -q      # 86 passed（Windows）
# 前端
npm run build                                         # tsc --noEmit + vite build
python docs/demo_check.py                             # 端到端 7/7
```

> 「N 项测试」指后端 `backend/tests/` 下 pytest 收集到的测试用例（`test_*.py` 里每个 `test_*` 函数算 1 项），
> 一次运行全部执行、全部通过；当前为 86 项。

## 已知限制

- 动态题使用 `PROVIDER=fake`（内存模拟）跑通全链路；`PROVIDER=docker` 需部署环境可访问 Docker（本机未验证）。管理员上传 Docker 镜像暂未实现（按需求搁置）。
- Flag 校验支持 `EXACT` / `CASE_INSENSITIVE`（哈希比对）；`REGEX` 因 flag 只存哈希暂不支持。
- 排行榜暗色模式仅冻结展示标记，不做快照冻结。
- Cookie 未设置 `Secure`，HTTPS 部署时需自行开启。
