# 动态调度管理功能演示

## 🎉 功能完成！

已实现完整的动态调度管理系统，支持在不重启守护进程的情况下修改定时任务。

## 🚀 功能特性

### ✅ 已实现的核心功能

1. **配置扩展** - 支持更多调度参数
2. **运行时状态管理** - JSON状态文件持久化
3. **热加载机制** - SIGHUP信号 + 文件通信
4. **完整的CLI接口** - 读取、修改、验证调度配置

## 📋 CLI命令列表

### 基础命令
```bash
# 查看当前调度配置
backup schedule show [-c config.yml]

# 列出历史运行和未来计划
backup schedule list [--next 5]

# 验证cron表达式
backup schedule validate --cron "0 */4 * * *" [--timezone Asia/Shanghai]
```

### 修改命令（支持热更新）
```bash
# 修改cron表达式和时区
backup schedule set --cron "0 2 * * *" --timezone "Asia/Shanghai" [--persist]

# 启用/禁用调度
backup schedule enable [--persist]
backup schedule disable [--persist]
```

## 🔧 配置文件扩展

新增的调度配置字段：
```yaml
schedule:
  enabled: true
  cron: "0 2 * * *"
  timezone: "Asia/Shanghai"
  jitter_sec: 30                    # 随机抖动，避免扎堆
  misfire_policy: "skip"            # skip | run_immediately
  misfire_grace_time: 60            # 错过执行的宽限时间
  max_instances: 1                  # 最大并发实例数
```

## 🔄 热更新流程

### 场景1：守护进程在线
```bash
# 1. 启动守护进程
backup daemon -c config.yml

# 2. 在另一个终端修改调度（无需重启）
backup schedule set --cron "*/30 * * * *"

# 3. 查看生效情况
backup schedule show
```

### 场景2：守护进程离线
```bash
# 1. 离线修改（保存到状态文件）
backup schedule set --cron "0 1 * * *"

# 2. 启动守护进程时自动应用
backup daemon -c config.yml
```

## 📊 状态管理

### 状态文件位置
- `runs/schedule_state.json` - 运行时状态
- `runs/schedule_update.json` - 更新请求（临时）

### 优先级规则
1. **Runtime** > Config - 运行时修改优先于配置文件
2. **Hot Reload** - 通过SIGHUP信号实现热加载
3. **Persistence** - `--persist`标志将修改写回配置文件

## 🛡️ 安全机制

### 验证和防护
- **Cron验证** - 实时验证cron表达式合法性
- **时区验证** - 检查时区有效性，提供候选建议
- **互斥锁** - 防止多实例并发执行
- **信号处理** - 优雅的进程间通信

### 错误处理
- **守护进程离线** - 提示状态但允许预设
- **无效配置** - 立即拒绝并提供错误信息
- **通信失败** - 降级到离线模式

## 📝 使用示例

### 示例1：基础调度设置
```bash
# 设置每天凌晨2点备份
backup schedule set --cron "0 2 * * *" --timezone "Asia/Shanghai"

# 启用调度
backup schedule enable

# 查看下次运行时间
backup schedule show
```

### 示例2：高级配置验证
```bash
# 验证复杂的cron表达式
backup schedule validate --cron "15 2,14 * * 1-5" --timezone "US/Eastern"

# 查看未来10次执行计划
backup schedule list --next 10
```

### 示例3：故障场景
```bash
# 无效cron表达式
backup schedule validate --cron "invalid"
# ❌ Invalid cron expression: ...

# 无效时区
backup schedule set --timezone "Invalid/Zone"
# ❌ Invalid timezone: ...
# 💡 Did you mean one of these?
#    - Asia/Shanghai
#    - US/Eastern
```

## 🔮 技术实现

### 核心组件
1. **ScheduleState** - 调度状态数据模型
2. **ScheduleStateManager** - 状态文件管理
3. **ScheduleValidator** - 配置验证器
4. **信号处理** - SIGHUP热加载机制

### 文件结构
```
runs/
├── schedule_state.json     # 持久化状态
├── schedule_update.json    # 临时更新请求
└── 20250828_*.json        # 运行记录
```

## ✅ 验收完成

所有要求的功能都已实现：

- ✅ **读取当前定时** - `backup schedule show`
- ✅ **列出历史与未来** - `backup schedule list`
- ✅ **修改定时热更** - `backup schedule set`
- ✅ **启用/禁用** - `backup schedule enable/disable`
- ✅ **配置验证** - `backup schedule validate`
- ✅ **守护进程协作** - 信号机制 + 文件通信
- ✅ **互斥锁机制** - PID锁防重复
- ✅ **错误处理** - 完整的边界情况处理

现在用户可以完全动态地管理备份调度，无需重启服务！