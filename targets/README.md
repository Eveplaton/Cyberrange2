# 基础靶标容器

一个独立网络隔离的「基础靶标」服务，用于演示《一阶段代码检查》第 6 步——宿主机访问基础靶标服务通道验证。

## 隔离设计

- **独立 bridge 网络** `cyber-target-net`：靶标容器不接入平台后端/数据库所在的网络，物理隔离。
- **非 root 运行**：容器内以 `appuser`（uid 10001）运行，被攻破后权限受限。
- **单一端口映射**：只把宿主机 `8080` 映射到容器内 `8000`，其余端口不暴露。
- **无特权**：不挂载 docker.sock、不使用 `--privileged`，并关闭 `no-new-privileges`。

## 启动与验证

```bash
cd targets
docker compose up -d --build          # 构建并启动靶标容器
docker compose ps                     # 查看容器状态（应为 Up）
docker network inspect cyber-target-net   # 独立网络配置
curl -i http://127.0.0.1:8080/        # 宿主机经映射端口访问 → 200 基础靶标服务运行正常
curl -i http://127.0.0.1:8080/flag    # 访问靶标 flag
```

> 平台后端的动态题实例（`PROVIDER=fake`）在无端口模板时，其访问地址回落为 `http://127.0.0.1:8080/`，即指向本基础靶标通道；宿主→容器的映射关系可在 `container_port_mappings` 表登记（`host_port=8080`、`container_port=8000`、`protocol=tcp`）。

## 本地无 Docker 时验证 server.py

```bash
PORT=8000 python targets/app/server.py   # 起一个本地等价服务
curl -i http://127.0.0.1:8000/           # 200
curl -i http://127.0.0.1:8000/flag       # 返回 FLAG 环境变量值
```
