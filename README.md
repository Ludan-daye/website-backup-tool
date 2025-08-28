# 🚀 Website Backup Tool

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Docker](https://img.shields.io/badge/docker-supported-blue.svg)](docker-compose.yml)

自动备份网站到 GitHub 的企业级工具，支持调度任务、增量备份、数据库导出等功能。

## ✨ 核心特性

- 📁 **文件备份**: 支持多目录、.backupignore 过滤规则
- 🗄️ **数据库支持**: MySQL、PostgreSQL、SQLite 自动导出
- ⏰ **定时调度**: Cron 表达式调度，Web 界面管理
- 🚀 **增量备份**: mtime_size 和 hash 两种检测模式
- 📦 **多种格式**: tar.gz 归档或目录结构保持
- 🔐 **安全加密**: GitHub PAT 加密存储，管理员权限控制
- 🌐 **Web 界面**: React + FastAPI，实时日志流
- 🐳 **容器化**: Docker Compose 一键部署

## 🎯 5分钟快速开始

### 方式一：Docker（推荐）

```bash
# 1. 克隆项目
git clone <repository>
cd website-backup-tool

# 2. 运行安装脚本
./docker/setup.sh

# 3. 配置环境变量
# 编辑 .env 文件，设置必要的环境变量：
# - X_ADMIN_TOKEN: 管理员令牌（必需）
# - GITHUB_TOKEN: GitHub个人访问令牌（可选）
# - TZ: 时区设置（默认 Asia/Shanghai）

# 4. 启动服务（一键部署）
docker compose up -d

# 5. 访问服务
# - Web界面: http://localhost:8080
# - API文档: http://localhost:8000/docs
```

### 方式二：本地安装

```bash
# 1. 安装
pip install -e .

# 2. 复制配置模板
cp config-quickstart.yml my-config.yml

# 3. 编辑配置文件
# - 修改 github.repo 为你的仓库
# - 修改 github.token 为你的 GitHub PAT
# - 修改 backup.paths 为你要备份的路径

# 4. 验证配置
backup validate -c my-config.yml

# 5. 测试运行
backup run -c my-config.yml --dry-run

# 6. 执行备份
backup run -c my-config.yml
```

## 📋 快速配置示例

```yaml
# my-config.yml
github:
  repo: "your-username/backup-repo"
  branch: "backup" 
  token: "ghp_your_token_here"

backup:
  paths:
    - "/var/www/html"
  mode: "archive"
  incremental:
    enabled: true
    mode: "mtime_size"
    only_on_change: true

database:
  enabled: false  # 需要时设为 true

log_level: "INFO"
```

## 🔧 CLI 命令

```bash
# 基础操作
backup validate -c config.yml      # 验证配置
backup run -c config.yml           # 执行备份
backup run --dry-run               # 预览备份内容
backup test-github -c config.yml   # 测试 GitHub 连接

# 调度管理
backup daemon -c config.yml        # 启动调度守护进程
backup daemon --list-jobs          # 查看调度任务
backup status                      # 查看状态

# Web API（后台运行）
python -m uvicorn src.website_backup.api:app --host 0.0.0.0 --port 8000
```

## 🌐 Web 界面功能

访问 `http://localhost:3000` 或 `http://localhost:8000/docs`

- **Dashboard**: 备份状态概览、下次运行时间
- **Secrets**: GitHub PAT 管理（加密存储）
- **Schedules**: Cron 调度配置、时区设置
- **Runs**: 运行历史、实时日志、取消运行
- **Config**: 配置验证、.backupignore 预览

## 📚 详细功能

### 🔐 GitHub PAT 管理
- 支持 `ghp_` 和 `github_pat_` 格式
- 加密存储（Fernet 对称加密）
- 权限验证和作用域检查
- 安全的轮换和删除

### ⏰ 调度系统
```bash
# Cron 表达式示例
"0 2 * * *"     # 每天凌晨 2:00
"*/30 * * * *"  # 每 30 分钟
"0 0 * * 0"     # 每周日午夜
```

### 🚀 增量备份
- **mtime_size**: 基于修改时间和文件大小（快速）
- **hash**: 基于文件内容哈希（精确）
- **only_on_change**: 无变化时跳过提交
- **变更摘要**: 详细的添加/修改/删除统计

### 🗄️ 数据库备份
```yaml
database:
  enabled: true
  type: "mysql"           # mysql, postgresql, sqlite
  host: "localhost"
  port: 3306
  username: "backup_user"
  password: "password"    # 或使用环境变量
  database: "mydb"
```

### 📦 备份模式
- **archive**: 创建 `.tar.gz` 压缩文件
- **tree**: 保持目录结构，不压缩

### 🔍 文件过滤
```bash
# .backupignore 示例
*.log
*.tmp
node_modules/
__pycache__/
!important.log  # 排除规则的例外
```

## 🐳 Docker 容器化部署

### 🚀 一键启动

项目提供完整的容器化解决方案，支持安全生产部署：

```bash
# 快速启动
./docker/setup.sh          # 环境初始化
docker compose up -d        # 后台启动服务

# 服务管理
docker compose ps           # 查看服务状态
docker compose logs -f      # 查看实时日志
docker compose down         # 停止服务
docker compose build       # 重新构建镜像
```

### 🔧 环境配置

复制并编辑环境变量文件：

```bash
cp docker/env.example .env
```

**核心配置项：**

| 变量名 | 描述 | 示例值 | 必需 |
|--------|------|--------|------|
| `X_ADMIN_TOKEN` | API管理员令牌 | `secure-admin-token-2024` | ✅ |
| `GITHUB_TOKEN` | GitHub个人访问令牌 | `ghp_xxxxxxxxxxxx` | 🔄 |
| `TZ` | 容器时区 | `Asia/Shanghai` | 🔄 |
| `API_PORT` | API服务端口 | `8000` | 🔄 |
| `WEB_PORT` | Web界面端口 | `8080` | 🔄 |
| `ALLOWED_ORIGINS` | CORS白名单 | `http://localhost:8080` | 🔄 |

### 🔒 安全特性

- **非root运行**: 容器内使用专用用户账号
- **只读根文件系统**: 防止容器逃逸攻击  
- **资源限制**: CPU和内存使用限制
- **健康检查**: 自动服务健康监测
- **敏感信息加密**: PAT令牌安全存储

### 📁 数据持久化

自动创建宿主机目录映射：

```
├── backups/     # 备份归档文件
├── runs/        # 运行状态和密钥
├── logs/        # 应用日志文件  
└── config/      # 配置文件(可选)
```

### 🏗️ 生产环境部署

**建议配置：**

```bash
# 1. 设置强安全令牌
X_ADMIN_TOKEN="$(openssl rand -base64 32)"

# 2. 启用HTTPS反向代理 
# 使用 Nginx/Traefik 提供 TLS 终结

# 3. 资源监控
docker compose logs --tail=100 -f  # 实时日志
docker stats                       # 资源使用

# 4. 自动备份配置文件
cp .env /backup/location/
```

**Docker Compose 覆盖配置 (生产)：**

```yaml
# docker-compose.override.yml
services:
  api:
    deploy:
      resources:
        limits:
          cpus: '2.0'
          memory: 2G
    environment:
      - LOG_LEVEL=WARNING
      
  web:
    ports:
      - "443:8080"  # HTTPS反代后端口
```

## 🛠️ 故障排查

### 常见问题

**1. GitHub 连接失败**
```bash
❌ GitHub validation failed: Invalid GitHub token or insufficient permissions
```
- 检查 PAT 是否有 `repo` 权限
- 确认仓库存在且可访问
- 验证 PAT 格式正确（`ghp_` 开头）

**2. 大文件跳过**
```bash
⚠️ Skipping large file (150.0MB): huge_file.dat
```
- 默认限制 100MB，可配置 `max_file_size_mb`
- 建议使用 Git LFS 处理大文件

**3. 数据库连接失败**
```bash
❌ Database backup failed: Access denied for user
```
- 检查数据库凭据
- 确认数据库工具已安装（mysqldump, pg_dump 等）
- 验证网络连接和权限

**4. 权限问题**
```bash
❌ Permission denied: /var/www/html
```
- 确保运行用户有读取权限
- Docker 中检查卷挂载权限

### 调试模式

```bash
# 启用详细日志
LOG_LEVEL=DEBUG backup run -c config.yml

# 检查配置
backup validate -c config.yml

# 测试连接
backup test-github -c config.yml
```

## 🤝 贡献指南

1. Fork 项目
2. 创建功能分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 创建 Pull Request

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情。

## 🔗 相关链接

- [API 文档](http://localhost:8000/docs) - Swagger UI
- [示例配置](EXAMPLES.md) - 详细配置示例
- [Docker Hub](https://hub.docker.com/r/your-username/website-backup-tool) - 官方镜像
- [GitHub Releases](https://github.com/your-username/website-backup-tool/releases) - 版本发布

---

⭐ 如果这个项目对你有帮助，请考虑给一个 Star！