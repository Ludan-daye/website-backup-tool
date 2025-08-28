# API接口契约文档

## 鉴权方式

所有API接口都需要在请求头中携带管理员Token：

```
X-Admin-Token: your-admin-secret-token
```

## 错误码约定

| HTTP状态码 | 错误类型 | 说明 |
|-----------|---------|------|
| 400 | `invalid_request` | 请求参数错误 |
| 401 | `unauthorized` | 未登录或Token无效 |
| 403 | `forbidden` | 权限不足 |
| 422 | `validation_error` | 数据验证失败 |
| 429 | `rate_limit` | 请求频率限制 |
| 500 | `internal_server_error` | 服务器内部错误 |
| 502 | `bad_gateway` | 外部服务错误（如GitHub API） |
| 503 | `service_unavailable` | 服务不可用 |

## GitHub密钥管理接口

### 1. 获取GitHub Token状态

**接口**: `GET /api/secrets/github/status`

**请求头**: 
```
X-Admin-Token: your-admin-token
```

**响应示例**:
```json
{
  "configured": true,
  "last4": "***abcd",
  "updated_at": "2025-08-28T10:30:00Z",
  "scopes": ["repo", "user:email"],
  "repo_access": true,
  "user": "username"
}
```

**字段说明**:
- `configured`: 是否已配置Token
- `last4`: Token后4位（安全显示）
- `updated_at`: 最后更新时间（ISO格式）
- `scopes`: Token权限范围
- `repo_access`: 是否有仓库访问权限
- `user`: GitHub用户名

### 2. 测试GitHub Token

**接口**: `POST /api/secrets/github/test`

**请求头**:
```
X-Admin-Token: your-admin-token
Content-Type: application/json
```

**请求体**:
```json
{
  "token": "ghp_1234567890abcdef..."
}
```

**成功响应**:
```json
{
  "success": true,
  "message": "Token valid for user: username",
  "data": {
    "user": "username",
    "scopes": ["repo", "user:email"],
    "repo_access": true
  }
}
```

**失败响应示例**:

*无效Token (401)*:
```json
{
  "error": "invalid_token",
  "message": "Invalid or expired token"
}
```

*权限不足 (403)*:
```json
{
  "error": "insufficient_permissions", 
  "message": "Token lacks required permissions"
}
```

*速率限制 (429)*:
```json
{
  "error": "rate_limit",
  "message": "GitHub API rate limit exceeded"
}
```

### 3. 保存GitHub Token

**接口**: `POST /api/secrets/github`

**请求头**:
```
X-Admin-Token: your-admin-token
Content-Type: application/json
Cache-Control: no-store
```

**请求体**:
```json
{
  "token": "ghp_1234567890abcdef..."
}
```

**成功响应**:
```json
{
  "success": true,
  "message": "GitHub token saved and hot-reloaded successfully",
  "data": {
    "user": "username",
    "scopes": ["repo", "user:email"],
    "repo_access": true,
    "last4": "***abcd",
    "updated_at": "2025-08-28T10:30:00Z"
  }
}
```

### 4. 轮换GitHub Token

**接口**: `POST /api/secrets/github/rotate`

**请求头**:
```
X-Admin-Token: your-admin-token
Content-Type: application/json
Cache-Control: no-store
```

**请求体**:
```json
{
  "token": "ghp_new_token_here..."
}
```

**成功响应**:
```json
{
  "success": true,
  "message": "GitHub token rotated successfully",
  "data": {
    "last4": "***efgh",
    "updated_at": "2025-08-28T11:00:00Z"
  }
}
```

### 5. 删除GitHub Token

**接口**: `DELETE /api/secrets/github`

**请求头**:
```
X-Admin-Token: your-admin-token
```

**成功响应**:
```json
{
  "success": true,
  "message": "GitHub token deleted successfully"
}
```

## 基础信息接口

### 1. 健康检查

**接口**: `GET /api/health`

**响应示例**:
```json
{
  "status": "ok",
  "version": "1.0.0",
  "timestamp": "2025-08-28T10:30:00Z",
  "scheduler": {
    "online": true,
    "next_run_at": "2025-08-28T12:00:00Z"
  }
}
```

### 2. 仪表盘摘要

**接口**: `GET /api/dashboard/summary`

**请求头**:
```
X-Admin-Token: your-admin-token
```

**响应示例**:
```json
{
  "github_configured": true,
  "github_user": "username",
  "github_last4": "***abcd",
  "next_run_at": "2025-08-28T12:00:00Z",
  "last_run": {
    "id": "20250828_103000",
    "success": true,
    "timestamp": "2025-08-28T10:30:00Z",
    "files_processed": 42,
    "total_size_mb": 5.2
  },
  "daemon_online": true
}
```

## 安全要求

### 1. HTTPS强制
- 所有涉及密钥的接口必须通过HTTPS访问
- HTTP请求应返回400错误并提示使用HTTPS

### 2. 缓存控制
密钥相关接口必须设置以下响应头：
```
Cache-Control: no-store, no-cache, must-revalidate
Pragma: no-cache
```

### 3. 敏感信息保护
- **绝不**在响应中返回完整的Token明文
- 只返回后4位用于识别：`***abcd`
- 错误消息不能包含敏感信息

### 4. 请求频率限制
- Token测试接口：每5秒最多1次请求
- Token保存/轮换：每分钟最多3次请求

## Mock响应（开发测试用）

### 环境变量
```bash
export X_ADMIN_TOKEN="admin-secret-token"
export MOCK_MODE="true"  # 开启Mock模式
```

### Mock数据特征
- Token状态：配置状态为true/false随机
- 用户名：固定为"mockuser"
- 权限范围：["repo", "user:email", "workflow"]
- 延迟：接口响应延迟200-500ms模拟网络

## 测试清单

### 功能测试
- [ ] Token状态正确显示（已配置/未配置）
- [ ] Token测试成功路径（有效Token）
- [ ] Token测试失败路径（无效/权限不足/速率限制）
- [ ] Token保存成功并热更新
- [ ] Token轮换功能正常
- [ ] Token删除功能正常
- [ ] 鉴权失败返回401
- [ ] 参数验证失败返回422

### 安全测试
- [ ] HTTP请求被拒绝（仅HTTPS）
- [ ] 响应头包含no-store
- [ ] Token明文永不出现在响应中
- [ ] 错误消息不泄露敏感信息
- [ ] 请求频率限制生效

### 异常测试  
- [ ] GitHub API不可用（502）
- [ ] 网络超时（502）
- [ ] 服务器内部错误（500）
- [ ] 并发请求处理正确