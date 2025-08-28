# Website Backup Tool - Docker Image
FROM python:3.11-slim

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    # 数据库客户端工具
    mysql-client \
    postgresql-client \
    sqlite3 \
    # Git（如果需要）
    git \
    # 网络工具
    curl \
    # 清理缓存
    && rm -rf /var/lib/apt/lists/*

# 设置工作目录
WORKDIR /app

# 复制项目文件
COPY pyproject.toml /app/
COPY src/ /app/src/
COPY README.md /app/
COPY LICENSE /app/ 2>/dev/null || true

# 安装Python依赖
RUN pip install --no-cache-dir --upgrade pip
RUN pip install --no-cache-dir -e .

# 创建数据目录
RUN mkdir -p /app/data/{logs,runs,backups,db_backups} && \
    mkdir -p /app/config

# 创建非特权用户
RUN useradd --create-home --shell /bin/bash backup && \
    chown -R backup:backup /app
USER backup

# 暴露API端口
EXPOSE 8000

# 环境变量
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/api/health || exit 1

# 默认启动API服务器
CMD ["python", "-m", "uvicorn", "src.website_backup.api:app", "--host", "0.0.0.0", "--port", "8000"]