FROM python:3.12-slim
WORKDIR /app
COPY app/server.py server.py
# 以非 root 用户运行，降低容器被攻破后的权限
RUN useradd -r -u 10001 appuser && chown -R appuser /app
USER appuser
EXPOSE 8000
ENV PORT=8000
CMD ["python", "server.py"]
