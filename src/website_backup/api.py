"""
FastAPI应用 - Web前端API接口
"""
from fastapi import FastAPI, HTTPException, Depends, Header, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
import logging
import os
from datetime import datetime
from pathlib import Path

from .secrets import secret_manager, GitHubTokenInfo, GitHubTokenRequest
from .config import AppConfig
from .backup import BackupExecutor
from .scheduler import BackupScheduler, ScheduleValidator
from .schedule_state import schedule_state_manager, ScheduleState
from .database_backup import DatabaseDumpExecutor

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Website Backup API",
    description="Web API for website backup management",
    version="1.0.0"
)

# CORS配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境中应该限制为具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 鉴权配置
ADMIN_TOKEN = os.getenv("X_ADMIN_TOKEN", "admin-secret-token")


class ErrorResponse(BaseModel):
    """错误响应模型"""
    error: str
    message: str
    details: Optional[Dict[str, Any]] = None


class SuccessResponse(BaseModel):
    """成功响应模型"""
    success: bool = True
    message: str
    data: Optional[Dict[str, Any]] = None


class ScheduleRequest(BaseModel):
    """调度配置请求模型"""
    enabled: bool
    cron: Optional[str] = None
    timezone: str = "UTC"
    jitter_sec: int = 0
    misfire_policy: str = "skip"
    misfire_grace_time: int = 60
    max_instances: int = 1


class ScheduleValidateRequest(BaseModel):
    """调度验证请求模型"""
    cron: str
    timezone: str = "UTC"


def verify_admin_token(x_admin_token: Optional[str] = Header(None)):
    """验证管理员token"""
    if not x_admin_token or x_admin_token != ADMIN_TOKEN:
        raise HTTPException(
            status_code=401,
            detail={"error": "unauthorized", "message": "Invalid or missing admin token"}
        )
    return x_admin_token


# 全局异常处理
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """HTTP异常处理器"""
    return JSONResponse(
        status_code=exc.status_code,
        content=exc.detail,
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate",
            "Pragma": "no-cache"
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """通用异常处理器"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "internal_server_error",
            "message": "An internal server error occurred"
        },
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate",
            "Pragma": "no-cache"
        }
    )


# ========== 健康检查接口 ==========

@app.get("/api/health")
async def health_check():
    """健康检查"""
    try:
        # 检查调度器状态（如果有的话）
        scheduler_status = {
            "online": False,
            "next_run_at": None
        }
        
        return {
            "status": "ok",
            "version": "1.0.0",
            "timestamp": datetime.utcnow().isoformat(),
            "scheduler": scheduler_status
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(
            status_code=503,
            detail={
                "error": "service_unavailable",
                "message": "Service health check failed"
            }
        )


# ========== GitHub密钥管理接口 ==========

@app.get("/api/secrets/github/status", response_model=GitHubTokenInfo)
async def get_github_token_status(admin_token: str = Depends(verify_admin_token)):
    """获取GitHub token状态（不返回明文）"""
    try:
        return secret_manager.get_github_token_info()
    except Exception as e:
        logger.error(f"Failed to get GitHub token status: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": "internal_error",
                "message": "Failed to retrieve token status"
            }
        )


@app.post("/api/secrets/github/test")
async def test_github_token(
    request: GitHubTokenRequest,
    admin_token: str = Depends(verify_admin_token)
):
    """测试GitHub token有效性"""
    try:
        if not request.token or len(request.token.strip()) == 0:
            raise HTTPException(
                status_code=422,
                detail={
                    "error": "validation_error",
                    "message": "Token cannot be empty"
                }
            )
        
        # 验证token格式
        token = request.token.strip()
        if not token.startswith(('ghp_', 'github_pat_')):
            raise HTTPException(
                status_code=422,
                detail={
                    "error": "invalid_format",
                    "message": "Invalid GitHub token format"
                }
            )
        
        # 测试token
        result = secret_manager.test_github_token(token)
        
        if result["success"]:
            return {
                "success": True,
                "message": result["message"],
                "data": {
                    "user": result.get("user"),
                    "scopes": result.get("scopes", []),
                    "repo_access": result.get("repo_access", False)
                }
            }
        else:
            # 根据错误类型返回适当的HTTP状态码
            if result["error"] == "invalid_token":
                status_code = 401
            elif result["error"] == "insufficient_permissions":
                status_code = 403
            elif result["error"] == "rate_limit":
                status_code = 429
            elif result["error"] in ["timeout", "connection_error"]:
                status_code = 502
            else:
                status_code = 400
            
            raise HTTPException(
                status_code=status_code,
                detail={
                    "error": result["error"],
                    "message": result["message"]
                }
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to test GitHub token: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": "internal_error",
                "message": "Failed to test token"
            }
        )


@app.post("/api/secrets/github")
async def save_github_token(
    request: GitHubTokenRequest,
    admin_token: str = Depends(verify_admin_token)
):
    """保存GitHub token并热更新"""
    try:
        if not request.token or len(request.token.strip()) == 0:
            raise HTTPException(
                status_code=422,
                detail={
                    "error": "validation_error",
                    "message": "Token cannot be empty"
                }
            )
        
        token = request.token.strip()
        
        # 首先测试token有效性
        test_result = secret_manager.test_github_token(token)
        if not test_result["success"]:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "invalid_token",
                    "message": test_result["message"]
                }
            )
        
        # 保存token
        if secret_manager.save_github_token(token):
            return {
                "success": True,
                "message": "GitHub token saved and hot-reloaded successfully",
                "data": {
                    "user": test_result.get("user"),
                    "scopes": test_result.get("scopes", []),
                    "repo_access": test_result.get("repo_access", False),
                    "last4": secret_manager._get_token_last4(token),
                    "updated_at": datetime.utcnow().isoformat()
                }
            }
        else:
            raise HTTPException(
                status_code=500,
                detail={
                    "error": "save_failed",
                    "message": "Failed to save token"
                }
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to save GitHub token: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": "internal_error",
                "message": "Failed to save token"
            }
        )


@app.post("/api/secrets/github/rotate")
async def rotate_github_token(
    request: GitHubTokenRequest,
    admin_token: str = Depends(verify_admin_token)
):
    """轮换GitHub token"""
    try:
        if not request.token or len(request.token.strip()) == 0:
            raise HTTPException(
                status_code=422,
                detail={
                    "error": "validation_error",
                    "message": "New token cannot be empty"
                }
            )
        
        token = request.token.strip()
        
        # 测试并轮换token
        if secret_manager.rotate_github_token(token):
            return {
                "success": True,
                "message": "GitHub token rotated successfully",
                "data": {
                    "last4": secret_manager._get_token_last4(token),
                    "updated_at": datetime.utcnow().isoformat()
                }
            }
        else:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "rotation_failed",
                    "message": "Failed to rotate token. Please verify the new token is valid."
                }
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to rotate GitHub token: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": "internal_error", 
                "message": "Failed to rotate token"
            }
        )


@app.delete("/api/secrets/github")
async def delete_github_token(admin_token: str = Depends(verify_admin_token)):
    """删除GitHub token"""
    try:
        if secret_manager.delete_github_token():
            return {
                "success": True,
                "message": "GitHub token deleted successfully"
            }
        else:
            raise HTTPException(
                status_code=500,
                detail={
                    "error": "deletion_failed",
                    "message": "Failed to delete token"
                }
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete GitHub token: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": "internal_error",
                "message": "Failed to delete token"
            }
        )


# ========== 基础信息接口 ==========

@app.get("/api/dashboard/summary")
async def get_dashboard_summary(admin_token: str = Depends(verify_admin_token)):
    """获取仪表盘摘要信息"""
    try:
        # 获取GitHub token状态
        github_status = secret_manager.get_github_token_info()
        
        # TODO: 获取最近运行记录、下次运行时间等
        
        return {
            "github_configured": github_status.configured,
            "github_user": github_status.user,
            "github_last4": github_status.last4,
            "next_run_at": None,  # 从调度器获取
            "last_run": None,     # 从运行记录获取
            "daemon_online": False  # 从调度器状态获取
        }
        
    except Exception as e:
        logger.error(f"Failed to get dashboard summary: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": "internal_error",
                "message": "Failed to get dashboard summary"
            }
        )


# ========== 调度管理接口 ==========

@app.get("/api/schedule")
async def get_schedule_config(admin_token: str = Depends(verify_admin_token)):
    """获取当前调度配置"""
    try:
        # 获取有效的调度状态
        current_state = schedule_state_manager.get_effective_state()
        
        # 检查守护进程状态
        is_daemon_running = schedule_state_manager.is_daemon_running()
        daemon_pid = schedule_state_manager.get_daemon_pid()
        
        response_data = {
            "enabled": current_state.enabled,
            "cron": current_state.cron,
            "timezone": current_state.timezone,
            "jitter_sec": current_state.jitter_sec,
            "misfire_policy": current_state.misfire_policy,
            "misfire_grace_time": current_state.misfire_grace_time,
            "max_instances": current_state.max_instances,
            "next_run_time": current_state.next_run_time.isoformat() if current_state.next_run_time else None,
            "last_run_time": current_state.last_run_time.isoformat() if current_state.last_run_time else None,
            "effective_cron": current_state.effective_cron,
            "source": current_state.source,
            "daemon_status": {
                "online": is_daemon_running,
                "pid": daemon_pid
            }
        }
        
        return response_data
        
    except Exception as e:
        logger.error(f"Failed to get schedule config: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": "internal_error",
                "message": "Failed to get schedule configuration"
            }
        )


@app.post("/api/schedule/validate")
async def validate_schedule_config(
    request: ScheduleValidateRequest,
    admin_token: str = Depends(verify_admin_token)
):
    """验证调度配置"""
    try:
        if not request.cron or not request.cron.strip():
            raise HTTPException(
                status_code=422,
                detail={
                    "error": "validation_error",
                    "message": "Cron expression cannot be empty"
                }
            )
        
        # 验证cron表达式
        is_valid, error_msg, next_times = ScheduleValidator.validate_cron(request.cron.strip())
        
        if not is_valid:
            return {
                "success": False,
                "message": f"Invalid cron expression: {error_msg}",
                "data": {
                    "valid": False,
                    "error": error_msg,
                    "next_runs": []
                }
            }
        
        # 验证时区
        tz_valid, tz_error, similar_zones = ScheduleValidator.validate_timezone(request.timezone)
        if not tz_valid:
            return {
                "success": False,
                "message": f"Invalid timezone: {tz_error}",
                "data": {
                    "valid": False,
                    "error": tz_error,
                    "similar_timezones": similar_zones
                }
            }
        
        # 返回验证成功结果和未来执行时间
        return {
            "success": True,
            "message": "Schedule configuration is valid",
            "data": {
                "valid": True,
                "cron": request.cron.strip(),
                "timezone": request.timezone,
                "next_runs": [t.isoformat() for t in next_times]
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to validate schedule config: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": "internal_error",
                "message": "Failed to validate schedule configuration"
            }
        )


@app.put("/api/schedule")
async def update_schedule_config(
    request: ScheduleRequest,
    admin_token: str = Depends(verify_admin_token)
):
    """更新调度配置"""
    try:
        # 如果启用，验证cron表达式
        if request.enabled:
            if not request.cron or not request.cron.strip():
                raise HTTPException(
                    status_code=422,
                    detail={
                        "error": "validation_error",
                        "message": "Cron expression is required when scheduling is enabled"
                    }
                )
            
            # 验证cron表达式
            is_valid, error_msg, _ = ScheduleValidator.validate_cron(request.cron.strip())
            if not is_valid:
                raise HTTPException(
                    status_code=422,
                    detail={
                        "error": "validation_error",
                        "message": f"Invalid cron expression: {error_msg}"
                    }
                )
            
            # 验证时区
            tz_valid, tz_error, _ = ScheduleValidator.validate_timezone(request.timezone)
            if not tz_valid:
                raise HTTPException(
                    status_code=422,
                    detail={
                        "error": "validation_error",
                        "message": f"Invalid timezone: {tz_error}"
                    }
                )
        
        # 更新调度状态
        update_data = {
            "enabled": request.enabled,
            "cron": request.cron.strip() if request.cron else None,
            "timezone": request.timezone,
            "jitter_sec": request.jitter_sec,
            "misfire_policy": request.misfire_policy,
            "misfire_grace_time": request.misfire_grace_time,
            "max_instances": request.max_instances
        }
        
        # 保存运行时状态
        success = schedule_state_manager.update_runtime_state(**update_data)
        
        if not success:
            raise HTTPException(
                status_code=500,
                detail={
                    "error": "save_failed",
                    "message": "Failed to save schedule configuration"
                }
            )
        
        # 如果守护进程在运行，通知热重载
        daemon_notified = False
        if schedule_state_manager.is_daemon_running():
            try:
                # 写入更新请求文件
                if schedule_state_manager.write_update_request(update_data):
                    # 发送SIGHUP信号通知守护进程重载
                    daemon_pid = schedule_state_manager.get_daemon_pid()
                    if daemon_pid:
                        import signal
                        os.kill(daemon_pid, signal.SIGHUP)
                        daemon_notified = True
                        logger.info(f"Sent SIGHUP to daemon process {daemon_pid}")
            except Exception as e:
                logger.warning(f"Failed to notify daemon: {e}")
        
        return {
            "success": True,
            "message": "Schedule configuration updated successfully",
            "data": {
                "enabled": request.enabled,
                "cron": request.cron.strip() if request.cron else None,
                "timezone": request.timezone,
                "daemon_notified": daemon_notified,
                "updated_at": datetime.utcnow().isoformat()
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update schedule config: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": "internal_error",
                "message": "Failed to update schedule configuration"
            }
        )


@app.get("/api/runs")
async def get_backup_runs(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    admin_token: str = Depends(verify_admin_token)
):
    """获取备份记录列表"""
    try:
        # 模拟备份记录数据
        # TODO: 从实际的数据库或日志文件中获取
        mock_runs = [
            {
                "id": "run_20250828_001",
                "timestamp": "2025-08-28T12:00:00Z",
                "status": "success",
                "files_processed": 245,
                "total_size_mb": 128.5,
                "duration_seconds": 45,
                "github_repo": "backup-repo",
                "branch": "main",
                "commit_hash": "a1b2c3d4e5f6",
                "error_message": None
            },
            {
                "id": "run_20250828_002", 
                "timestamp": "2025-08-28T06:00:00Z",
                "status": "error",
                "files_processed": 102,
                "total_size_mb": 67.2,
                "duration_seconds": 23,
                "github_repo": "backup-repo",
                "branch": "main",
                "commit_hash": None,
                "error_message": "Network timeout during upload"
            },
            {
                "id": "run_20250827_001",
                "timestamp": "2025-08-27T18:00:00Z", 
                "status": "success",
                "files_processed": 198,
                "total_size_mb": 95.8,
                "duration_seconds": 38,
                "github_repo": "backup-repo",
                "branch": "main",
                "commit_hash": "f6e5d4c3b2a1",
                "error_message": None
            }
        ]
        
        # 分页计算
        total = len(mock_runs)
        start_idx = (page - 1) * limit
        end_idx = min(start_idx + limit, total)
        runs_page = mock_runs[start_idx:end_idx]
        
        return {
            "success": True,
            "data": {
                "runs": runs_page,
                "pagination": {
                    "page": page,
                    "limit": limit,
                    "total": total,
                    "pages": (total + limit - 1) // limit
                }
            }
        }
    except Exception as e:
        logger.error(f"Failed to get backup runs: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": "internal_error", 
                "message": "Failed to retrieve backup runs"
            }
        )


@app.get("/api/runs/active")
async def get_active_run(admin_token: str = Depends(verify_admin_token)):
    """获取当前活动的备份任务信息"""
    try:
        from .state import state_manager
        
        active_pid = state_manager.get_active_backup_pid()
        
        if not active_pid:
            return {
                "active": False,
                "pid": None,
                "run_id": None
            }
        
        # 检查进程是否真的还在运行
        try:
            os.kill(active_pid, 0)
            return {
                "active": True,
                "pid": active_pid,
                "run_id": f"active_{active_pid}",
                "started_at": None  # 可以从状态文件获取，如果需要的话
            }
        except ProcessLookupError:
            # 进程已经结束但锁未清理
            state_manager.release_lock()
            return {
                "active": False,
                "pid": None,
                "run_id": None
            }
            
    except Exception as e:
        logger.error(f"Failed to get active run: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": "internal_error", 
                "message": "Failed to get active run information"
            }
        )


@app.get("/api/runs/{run_id}")
async def get_backup_run_details(
    run_id: str,
    admin_token: str = Depends(verify_admin_token)
):
    """获取单个备份记录详情"""
    try:
        # TODO: 从实际存储中获取详细信息
        if run_id == "run_20250828_001":
            return {
                "success": True,
                "data": {
                    "id": run_id,
                    "timestamp": "2025-08-28T12:00:00Z",
                    "status": "success",
                    "files_processed": 245,
                    "total_size_mb": 128.5,
                    "duration_seconds": 45,
                    "github_repo": "backup-repo",
                    "branch": "main", 
                    "commit_hash": "a1b2c3d4e5f6",
                    "error_message": None,
                    "details": {
                        "files_by_type": {
                            "html": 89,
                            "css": 23,
                            "js": 67,
                            "images": 45,
                            "other": 21
                        },
                        "largest_files": [
                            {"name": "bundle.js", "size_kb": 256.8},
                            {"name": "styles.css", "size_kb": 89.2},
                            {"name": "index.html", "size_kb": 45.6}
                        ]
                    }
                }
            }
        else:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": "not_found",
                    "message": f"Backup run {run_id} not found"
                }
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get backup run details: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": "internal_error",
                "message": "Failed to retrieve backup run details"
            }
        )


@app.post("/api/runs/{run_id}/cancel")
async def cancel_backup_run(
    run_id: str,
    admin_token: str = Depends(verify_admin_token)
):
    """取消正在运行的备份任务"""
    try:
        # 检查是否有活动的备份进程
        from .state import state_manager
        
        active_pid = state_manager.get_active_backup_pid()
        
        if not active_pid:
            # Idempotent response - cancelling when nothing is running is still "success"
            return {
                "success": True,
                "message": "No active backup run to cancel",
                "data": {
                    "run_id": run_id,
                    "pid": None,
                    "cancelled_at": datetime.utcnow().isoformat(),
                    "was_running": False
                }
            }
        
        # 尝试终止进程
        success = state_manager.kill_backup_process(active_pid)
        
        if not success:
            raise HTTPException(
                status_code=500,
                detail={
                    "error": "kill_failed",
                    "message": "Failed to terminate backup process"
                }
            )
            
        return {
            "success": True,
            "message": f"Backup run cancellation requested",
            "data": {
                "run_id": run_id,
                "pid": active_pid,
                "cancelled_at": datetime.utcnow().isoformat(),
                "was_running": True
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to cancel backup run: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": "internal_error",
                "message": "Failed to cancel backup run"
            }
        )


# ========== 数据库管理接口 ==========

class DatabaseTestRequest(BaseModel):
    """数据库测试请求模型"""
    name: Optional[str] = None  # 指定要测试的数据库名称，为空则测试全部


class DatabaseDumpRequest(BaseModel):
    """数据库导出请求模型"""  
    name: Optional[str] = None  # 指定要导出的数据库名称，为空则导出全部
    

@app.get("/api/database/config")
async def get_database_config(admin_token: str = Depends(verify_admin_token)):
    """获取数据库配置信息"""
    try:
        config_path = os.getenv('CONFIG_PATH', 'config.yml')
        if not os.path.exists(config_path):
            raise HTTPException(
                status_code=404,
                detail={
                    "error": "config_not_found",
                    "message": f"Configuration file not found: {config_path}"
                }
            )
        
        app_config = AppConfig.from_yaml(config_path)
        
        if not app_config.database.enabled:
            return {
                "success": True,
                "message": "Database backup is disabled",
                "data": {
                    "enabled": False,
                    "items": []
                }
            }
        
        # 格式化数据库配置信息（不包含敏感信息）
        database_items = []
        for item in app_config.database.items:
            item_data = {
                "name": item.name,
                "engine": item.engine,
                "host": item.host,
                "port": item.port,
                "user": item.user,
                "database": item.database,
                "path": item.path,
                "compress": item.compress,
                "timeout_sec": item.timeout_sec,
                "ignore_tables": item.ignore_tables,
                "password_env_set": bool(item.password_env and os.getenv(item.password_env))
            }
            database_items.append(item_data)
        
        return {
            "success": True,
            "message": "Database configuration retrieved",
            "data": {
                "enabled": app_config.database.enabled,
                "items": database_items
            }
        }
        
    except FileNotFoundError as e:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "config_not_found",
                "message": f"Configuration file not found: {e}"
            }
        )
    except Exception as e:
        logger.error(f"Failed to get database config: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": "internal_error",
                "message": "Failed to retrieve database configuration"
            }
        )


@app.post("/api/database/validate")
async def validate_database_config(admin_token: str = Depends(verify_admin_token)):
    """验证数据库配置"""
    try:
        config_path = os.getenv('CONFIG_PATH', 'config.yml')
        if not os.path.exists(config_path):
            raise HTTPException(
                status_code=404,
                detail={
                    "error": "config_not_found",
                    "message": f"Configuration file not found: {config_path}"
                }
            )
        
        app_config = AppConfig.from_yaml(config_path)
        
        if not app_config.database.enabled:
            return {
                "success": True,
                "message": "Database backup is disabled",
                "data": {
                    "enabled": False,
                    "validation_errors": {}
                }
            }
        
        # 执行配置验证
        validation_errors = app_config.database.validate_all_items()
        
        if validation_errors:
            return {
                "success": False,
                "message": "Database configuration validation failed",
                "data": {
                    "enabled": True,
                    "validation_errors": validation_errors
                }
            }
        else:
            return {
                "success": True,
                "message": "Database configuration is valid",
                "data": {
                    "enabled": True,
                    "validation_errors": {},
                    "database_count": len(app_config.database.items)
                }
            }
        
    except FileNotFoundError as e:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "config_not_found",
                "message": f"Configuration file not found: {e}"
            }
        )
    except Exception as e:
        logger.error(f"Failed to validate database config: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": "internal_error",
                "message": "Failed to validate database configuration"
            }
        )


@app.post("/api/database/test")
async def test_database_connections(
    request: DatabaseTestRequest,
    admin_token: str = Depends(verify_admin_token)
):
    """测试数据库连接"""
    try:
        config_path = os.getenv('CONFIG_PATH', 'config.yml')
        if not os.path.exists(config_path):
            raise HTTPException(
                status_code=404,
                detail={
                    "error": "config_not_found",
                    "message": f"Configuration file not found: {config_path}"
                }
            )
        
        app_config = AppConfig.from_yaml(config_path)
        
        if not app_config.database.enabled:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "database_disabled",
                    "message": "Database backup is disabled in configuration"
                }
            )
        
        if not app_config.database.items:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "no_databases_configured",
                    "message": "No database items configured"
                }
            )
        
        # 验证配置
        validation_errors = app_config.database.validate_all_items()
        if validation_errors:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "validation_failed",
                    "message": "Database configuration validation failed",
                    "details": validation_errors
                }
            )
        
        # 过滤要测试的数据库
        databases_to_test = app_config.database.items
        if request.name:
            databases_to_test = [db for db in app_config.database.items if db.name == request.name]
            if not databases_to_test:
                raise HTTPException(
                    status_code=404,
                    detail={
                        "error": "database_not_found",
                        "message": f"Database '{request.name}' not found in configuration"
                    }
                )
        
        # 执行连接测试
        test_results = {}
        success_count = 0
        
        import tempfile
        with tempfile.TemporaryDirectory() as temp_dir:
            executor = DatabaseDumpExecutor(
                temp_dir=Path(temp_dir),
                output_dir=Path(temp_dir),
                run_id="api_test"
            )
            
            for db_item in databases_to_test:
                try:
                    if db_item.engine == 'mysql':
                        result = executor._test_mysql_connection(db_item)
                    elif db_item.engine == 'postgres':
                        result = executor._test_postgres_connection(db_item)
                    elif db_item.engine == 'sqlite':
                        result = executor._test_sqlite_connection(db_item)
                    else:
                        result = {
                            'success': False, 
                            'message': f'Unsupported engine: {db_item.engine}'
                        }
                    
                    test_results[db_item.name] = result
                    if result['success']:
                        success_count += 1
                        
                except Exception as e:
                    test_results[db_item.name] = {
                        'success': False,
                        'message': f'Test failed: {str(e)}'
                    }
        
        # 返回测试结果
        total_tests = len(databases_to_test)
        all_passed = success_count == total_tests
        
        return {
            "success": all_passed,
            "message": f"Database connection tests completed: {success_count}/{total_tests} passed",
            "data": {
                "test_results": test_results,
                "summary": {
                    "total_tests": total_tests,
                    "passed": success_count,
                    "failed": total_tests - success_count,
                    "all_passed": all_passed
                }
            }
        }
        
    except HTTPException:
        raise
    except FileNotFoundError as e:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "config_not_found",
                "message": f"Configuration file not found: {e}"
            }
        )
    except Exception as e:
        logger.error(f"Failed to test database connections: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": "internal_error",
                "message": "Failed to test database connections"
            }
        )


@app.post("/api/database/dump")
async def dump_databases(
    request: DatabaseDumpRequest,
    admin_token: str = Depends(verify_admin_token)
):
    """创建数据库导出"""
    try:
        config_path = os.getenv('CONFIG_PATH', 'config.yml')
        if not os.path.exists(config_path):
            raise HTTPException(
                status_code=404,
                detail={
                    "error": "config_not_found",
                    "message": f"Configuration file not found: {config_path}"
                }
            )
        
        app_config = AppConfig.from_yaml(config_path)
        
        if not app_config.database.enabled:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "database_disabled",
                    "message": "Database backup is disabled in configuration"
                }
            )
        
        if not app_config.database.items:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "no_databases_configured",
                    "message": "No database items configured"
                }
            )
        
        # 验证配置
        validation_errors = app_config.database.validate_all_items()
        if validation_errors:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "validation_failed",
                    "message": "Database configuration validation failed",
                    "details": validation_errors
                }
            )
        
        # 过滤要导出的数据库
        databases_to_dump = app_config.database.items
        if request.name:
            databases_to_dump = [db for db in app_config.database.items if db.name == request.name]
            if not databases_to_dump:
                raise HTTPException(
                    status_code=404,
                    detail={
                        "error": "database_not_found",
                        "message": f"Database '{request.name}' not found in configuration"
                    }
                )
        
        # 执行数据库导出
        import tempfile
        from pathlib import Path
        
        output_dir = Path("db_dumps") / datetime.now().strftime("%Y%m%d_%H%M%S")
        output_dir.mkdir(parents=True, exist_ok=True)
        
        with tempfile.TemporaryDirectory() as temp_dir:
            executor = DatabaseDumpExecutor(
                temp_dir=Path(temp_dir),
                output_dir=output_dir,
                run_id=f"api_dump_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            )
            
            dump_results = executor.backup_all_databases(databases_to_dump)
            
            # 格式化返回结果
            formatted_results = []
            success_count = 0
            total_size_mb = 0.0
            
            for result in dump_results:
                formatted_result = {
                    "database_name": result.database_name,
                    "database_engine": result.database_engine,
                    "success": result.success,
                    "duration_seconds": result.duration_seconds,
                    "size_mb": result.size_mb,
                    "output_path": str(result.output_path) if result.output_path else None,
                    "error_message": result.error_message
                }
                formatted_results.append(formatted_result)
                
                if result.success:
                    success_count += 1
                    total_size_mb += result.size_mb
            
            total_dumps = len(dump_results)
            all_successful = success_count == total_dumps
            
            return {
                "success": all_successful,
                "message": f"Database dump completed: {success_count}/{total_dumps} successful",
                "data": {
                    "dump_results": formatted_results,
                    "output_directory": str(output_dir),
                    "summary": {
                        "total_dumps": total_dumps,
                        "successful": success_count,
                        "failed": total_dumps - success_count,
                        "total_size_mb": round(total_size_mb, 2),
                        "all_successful": all_successful
                    }
                }
            }
        
    except HTTPException:
        raise
    except FileNotFoundError as e:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "config_not_found",
                "message": f"Configuration file not found: {e}"
            }
        )
    except Exception as e:
        logger.error(f"Failed to dump databases: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": "internal_error",
                "message": "Failed to dump databases"
            }
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)