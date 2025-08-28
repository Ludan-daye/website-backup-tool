# Website Backup Tool - Examples

## 快速开始

### 1. 基础配置

创建 `config.yml`：

```yaml
github:
  repo: "your-username/backup-repo"  # 你的GitHub仓库
  branch: "backup"                   # 备份分支
  token: "ghp_xxxxxxxxxxxxxxxxxxxx"  # GitHub Personal Access Token

backup:
  paths:
    - "/var/www/html"                # 网站目录
    - "/etc/nginx"                   # 配置文件
  
  include:
    - "*.html"
    - "*.css"
    - "*.js"
    - "*.php"
    - "*.conf"
  
  exclude:
    - "*.log"
    - "cache/*"
    - "node_modules/*"
  
  compress: true                     # 启用压缩
  incremental: true                  # 增量备份

database:
  enabled: false                     # 暂不启用数据库备份

log_level: "INFO"
```

### 2. 基本用法

```bash
# 验证配置
backup validate -c config.yml

# 测试GitHub连接
backup test-github -c config.yml

# 干运行（预览）
backup run -c config.yml --dry-run

# 执行备份
backup run -c config.yml

# 仅本地备份（不推送到GitHub）
backup run -c config.yml --no-push
```

### 3. 高级配置示例

#### WordPress网站备份

```yaml
github:
  repo: "myname/wordpress-backup"
  branch: "main"
  token: "ghp_your_token_here"

backup:
  paths:
    - "/var/www/wordpress"
    - "/etc/apache2/sites-available"
  
  include:
    - "*.php"
    - "*.html"
    - "*.css"
    - "*.js"
    - "*.conf"
    - "*.htaccess"
  
  exclude:
    - "wp-content/cache/*"
    - "wp-content/uploads/backup-*"
    - "*.log"
    - "*.tmp"
  
  compress: true
  incremental: true

database:
  enabled: true
  type: "mysql"
  host: "localhost"
  port: 3306
  username: "backup_user"
  password: "your_password"
  database: "wordpress_db"

log_level: "INFO"
log_file: "/var/log/website-backup.log"
```

#### 静态网站备份

```yaml
github:
  repo: "company/static-site-backup"
  branch: "backup"
  token: "ghp_your_token_here"

backup:
  paths:
    - "/var/www/static-site"
    - "/etc/nginx/sites-available/static-site"
  
  include:
    - "*.html"
    - "*.css"
    - "*.js"
    - "*.png"
    - "*.jpg"
    - "*.gif"
    - "*.conf"
  
  exclude:
    - "*.log"
    - "*.tmp"
    - "node_modules/*"
    - "src/*"  # 排除源码，只备份构建结果
  
  compress: false  # 保持文件结构
  incremental: true

log_level: "DEBUG"
```

## CLI 命令详解

### backup run

主要的备份命令

```bash
backup run [OPTIONS]

选项:
  -c, --config PATH    配置文件路径 (默认: config.yml)
  --dry-run           预览模式，不执行实际备份
  --no-push           跳过GitHub推送，仅本地备份
```

### backup validate

验证配置文件

```bash
backup validate [OPTIONS]

选项:
  -c, --config PATH    配置文件路径 (默认: config.yml)
```

### backup test-github

测试GitHub连接

```bash
backup test-github [OPTIONS]

选项:
  -c, --config PATH    配置文件路径 (默认: config.yml)
```

## 实际使用场景

### 场景1：开发环境快速备份

```bash
# 开发时快速备份到本地
backup run --no-push --dry-run    # 预览
backup run --no-push              # 执行本地备份
```

### 场景2：生产环境自动备份

```bash
# 添加到crontab
0 2 * * * /usr/local/bin/backup run -c /etc/backup/config.yml
```

### 场景3：手动完整备份

```bash
# 先验证配置
backup validate

# 测试GitHub连接
backup test-github

# 预览备份内容
backup run --dry-run

# 执行完整备份
backup run
```

## 故障排除

### GitHub相关问题

1. **Token权限不足**
   ```
   ❌ GitHub connection failed: Invalid GitHub token or insufficient permissions
   ```
   - 确保token有repo权限
   - 检查仓库是否存在且可访问

2. **分支不存在**
   - 工具会自动创建指定分支
   - 确保有创建分支的权限

### 文件扫描问题

1. **权限不足**
   - 确保运行用户有读取目标目录的权限
   - 使用sudo运行（如需要）

2. **大文件跳过**
   ```
   ⚠️ Skipping large file (110.0MB): huge_file.dat
   ```
   - 默认100MB限制
   - 大文件会被自动跳过

### 配置问题

使用 `backup validate` 命令检查配置：

```bash
backup validate -c your-config.yml
```

常见错误：
- 路径不存在
- GitHub仓库格式错误
- 缺少必需字段

## 最佳实践

1. **使用.backupignore文件**
   ```
   # 在备份目录中创建 .backupignore
   *.log
   *.tmp
   cache/
   node_modules/
   .git/
   ```

2. **定期测试恢复**
   - 从GitHub下载备份
   - 验证文件完整性

3. **监控备份状态**
   - 设置日志文件
   - 配置邮件通知（未来版本）

4. **安全考虑**
   - 使用只读token（如可能）
   - 定期轮换token
   - 不在配置文件中明文存储密码