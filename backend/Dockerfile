FROM python:3.12-slim
WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

ENV PORT=8000
EXPOSE 8000

# 启动时 init_db() 自动建表 + 幂等迁移，factory() 自动 seed
CMD ["python", "-m", "uvicorn", "app.server:factory", "--factory", "--host", "0.0.0.0", "--port", "8000"]
