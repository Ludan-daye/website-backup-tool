#!/usr/bin/env python3
"""
API服务器启动脚本
用于开发和测试API接口
"""
import os
import sys
import logging
from pathlib import Path

# 添加项目路径到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root / "src"))

# 设置环境变量
os.environ.setdefault("X_ADMIN_TOKEN", "admin-secret-token")
os.environ.setdefault("PYTHONPATH", str(project_root / "src"))

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("api.log")
    ]
)

if __name__ == "__main__":
    import uvicorn
    from website_backup.api import app
    
    print("🚀 Starting Website Backup API Server...")
    print(f"📁 Project Root: {project_root}")
    print(f"🔑 Admin Token: {os.environ.get('X_ADMIN_TOKEN')}")
    print(f"🌐 API Docs: http://localhost:8000/docs")
    print(f"📋 Health Check: http://localhost:8000/api/health")
    print("=" * 50)
    
    uvicorn.run(
        "website_backup.api:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        reload_dirs=[str(project_root / "src")],
        log_level="info"
    )