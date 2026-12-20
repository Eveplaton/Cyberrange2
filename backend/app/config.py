"""运行配置：环境变量优先，本地默认值可跑。"""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite:///cyber.db"
    session_key: str = ""                       # JWT / flag 密钥，seed 前固定一个长随机串
    provider: str = "fake"                      # fake（内存，本地/测试）| docker（部署时启用）
    target_host: str = "127.0.0.1"              # 选手访问实例的宿主机地址
    docker_network: str = "cyber-target-net"    # 基础靶标容器接入的独立网络
    team_cidr_pool: str = "172.20.0.0/16"       # 队伍网段池（docker provider）
    submit_min_interval: int = 0                # 同题最小提交间隔（秒），0 关闭
    submit_max_fails: int = 0                   # 每分钟错误提交上限，0 关闭
    upload_dir: str = "uploads"                 # 附件上传目录


settings = Settings()
