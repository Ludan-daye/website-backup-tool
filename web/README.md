# 网站备份管理系统 - 前端

基于 React + TypeScript + Vite 构建的现代化网站备份管理系统前端界面。

## ✨ 特性

- 🎯 **TypeScript** - 完整的类型安全支持
- ⚡ **Vite** - 极速的开发体验和构建
- 🎨 **Tailwind CSS** - 现代化的样式系统
- 🧩 **shadcn/ui** - 高质量的 UI 组件库
- 🔄 **TanStack Query** - 强大的数据获取和缓存
- 🛡️ **安全设计** - 环境变量验证和错误边界
- 📱 **响应式设计** - 适配各种屏幕尺寸

## 🚀 快速开始

### 环境要求

- Node.js >= 18.0.0
- npm >= 9.0.0

### 安装依赖

```bash
npm install
```

### 环境配置

复制环境变量模板并配置：

```bash
cp .env.example .env.local
```

编辑 `.env.local` 文件：

```env
# API Configuration
VITE_API_URL=http://localhost:8000

# Admin Token for API access (REQUIRED)
VITE_ADMIN_TOKEN=your-admin-token-here

# App Information 
VITE_APP_VERSION=1.0.0

# Development Settings
VITE_DEBUG=false
VITE_ENABLE_DEVTOOLS=true

# Security Settings
VITE_ENABLE_HTTPS=false
```

### 开发

```bash
npm run dev
```

应用将在 http://localhost:5173 启动

### 构建

```bash
npm run build
```

### 预览构建结果

```bash
npm run preview
```

## 📁 项目结构

```
src/
├── components/          # 可复用组件
│   ├── ui/             # 基础 UI 组件
│   ├── layout/         # 布局组件
│   └── errors/         # 错误处理组件
├── pages/              # 页面组件
├── hooks/              # 自定义 Hooks
├── lib/                # 工具库
│   ├── api.ts          # API 客户端
│   ├── utils.ts        # 通用工具函数
│   └── env.ts          # 环境变量管理
├── contexts/           # React Context
└── types/              # TypeScript 类型定义
```

## 🔧 开发脚本

| 命令 | 描述 |
|------|------|
| `npm run dev` | 启动开发服务器 |
| `npm run build` | 构建生产版本 |
| `npm run preview` | 预览构建结果 |
| `npm run lint` | 运行 ESLint 检查 |
| `npm run lint:fix` | 修复 ESLint 问题 |
| `npm run format` | 格式化代码 (Prettier) |
| `npm run type-check` | 运行 TypeScript 类型检查 |

## 🔒 安全配置

### 环境变量验证

应用启动时会自动验证关键环境变量：
- 生产环境必须配置 `VITE_ADMIN_TOKEN`
- 自动检测不安全的配置并发出警告

### 安全警告系统

前端界面会显示安全警告：
- 管理员令牌未配置
- 非 HTTPS 连接 (生产环境)
- 调试模式启用 (生产环境)

## 🎨 UI 组件

使用 shadcn/ui 组件库，支持：
- 卡片 (Card)
- 按钮 (Button) 
- 输入框 (Input)
- 徽章 (Badge)
- 加载状态 (Loading)
- 错误显示 (Error)

## 📡 API 集成

### 数据获取

使用 TanStack Query 进行数据管理：
- 自动缓存和重新验证
- 后台数据同步
- 乐观更新
- 错误处理和重试

### API 端点

主要的 API 集成包括：
- `/api/system/status` - 系统状态
- `/api/health` - 健康检查
- `/api/secrets/github/*` - GitHub 令牌管理

## 🚦 开发工作流

1. **代码规范**: 使用 ESLint + Prettier
2. **类型检查**: TypeScript 严格模式
3. **Git Hooks**: 提交前自动检查和格式化
4. **热重载**: Vite HMR 支持

## 🌐 浏览器支持

- Chrome >= 87
- Firefox >= 78
- Safari >= 14
- Edge >= 88

## 📝 开发注意事项

1. **环境变量**: 所有环境变量都有前缀 `VITE_`
2. **路径别名**: 使用 `@/` 引用 src 目录
3. **类型安全**: 启用 TypeScript 严格模式
4. **错误边界**: 全局错误捕获和用户友好的错误页面
5. **安全第一**: 敏感信息不会暴露到客户端

## 🔗 相关链接

- [后端 API 文档](../API_CONTRACT.md)
- [Vite 文档](https://vitejs.dev/)
- [React 文档](https://react.dev/)
- [Tailwind CSS](https://tailwindcss.com/)
- [shadcn/ui](https://ui.shadcn.com/)
