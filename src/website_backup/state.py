import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, asdict
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class RunStatus(Enum):
    """运行状态"""
    RUNNING = "running"
    SUCCESS = "success" 
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class RunInfo:
    """单次运行信息"""
    run_id: str
    start_time: datetime
    end_time: Optional[datetime] = None
    status: RunStatus = RunStatus.RUNNING
    
    # 备份统计
    files_processed: int = 0
    files_skipped: int = 0
    total_size: int = 0
    
    # 产出信息
    archive_path: Optional[str] = None
    commit_hash: Optional[str] = None
    github_pushed: bool = False
    
    # 错误信息
    error_message: Optional[str] = None
    
    # 配置摘要
    config_summary: Dict[str, Any] = None
    
    @property
    def duration(self) -> Optional[float]:
        """运行时长（秒）"""
        if self.end_time and self.start_time:
            return (self.end_time - self.start_time).total_seconds()
        return None
    
    @property
    def total_size_mb(self) -> float:
        """总大小（MB）"""
        return round(self.total_size / 1024 / 1024, 2)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于JSON序列化）"""
        data = asdict(self)
        # 转换datetime为ISO字符串
        if self.start_time:
            data['start_time'] = self.start_time.isoformat()
        if self.end_time:
            data['end_time'] = self.end_time.isoformat()
        # 转换枚举
        data['status'] = self.status.value
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'RunInfo':
        """从字典创建（用于JSON反序列化）"""
        # 转换ISO字符串为datetime
        if 'start_time' in data and data['start_time']:
            data['start_time'] = datetime.fromisoformat(data['start_time'])
        if 'end_time' in data and data['end_time']:
            data['end_time'] = datetime.fromisoformat(data['end_time'])
        # 转换状态枚举
        if 'status' in data:
            data['status'] = RunStatus(data['status'])
        
        return cls(**data)


class StateManager:
    """状态管理器"""
    
    def __init__(self, state_dir: Path = Path("runs")):
        self.state_dir = state_dir
        self.state_dir.mkdir(exist_ok=True)
        self.lock_file = self.state_dir / "backup.lock"
        self.current_run: Optional[RunInfo] = None
    
    def acquire_lock(self) -> bool:
        """获取执行锁，防止并发执行"""
        try:
            if self.lock_file.exists():
                # 检查是否是僵尸锁（进程不存在）
                with open(self.lock_file, 'r') as f:
                    data = json.load(f)
                
                pid = data.get('pid')
                if pid and self._is_process_running(pid):
                    logger.warning(f"Another backup process is running (PID: {pid})")
                    return False
                else:
                    logger.info("Removing stale lock file")
                    self.lock_file.unlink()
            
            # 创建新锁
            lock_data = {
                'pid': os.getpid(),
                'start_time': datetime.now(timezone.utc).isoformat(),
                'hostname': os.uname().nodename if hasattr(os, 'uname') else 'unknown'
            }
            
            with open(self.lock_file, 'w') as f:
                json.dump(lock_data, f, indent=2)
            
            logger.info(f"Acquired backup lock (PID: {os.getpid()})")
            return True
            
        except Exception as e:
            logger.error(f"Failed to acquire lock: {e}")
            return False
    
    def release_lock(self) -> None:
        """释放执行锁"""
        try:
            if self.lock_file.exists():
                self.lock_file.unlink()
                logger.info("Released backup lock")
        except Exception as e:
            logger.error(f"Failed to release lock: {e}")
    
    def _is_process_running(self, pid: int) -> bool:
        """检查进程是否还在运行"""
        try:
            import psutil
            return psutil.pid_exists(pid)
        except ImportError:
            # 如果没有psutil，使用系统调用
            try:
                os.kill(pid, 0)
                return True
            except OSError:
                return False
    
    def start_run(self, config_summary: Dict[str, Any] = None) -> RunInfo:
        """开始一次运行"""
        run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        self.current_run = RunInfo(
            run_id=run_id,
            start_time=datetime.now(timezone.utc),
            config_summary=config_summary or {}
        )
        
        logger.info(f"Started backup run: {run_id}")
        return self.current_run
    
    def finish_run(self, status: RunStatus, error_message: str = None) -> None:
        """结束当前运行"""
        if not self.current_run:
            logger.warning("No current run to finish")
            return
        
        self.current_run.end_time = datetime.now(timezone.utc)
        self.current_run.status = status
        if error_message:
            self.current_run.error_message = error_message
        
        # 保存到文件
        self._save_run(self.current_run)
        
        logger.info(f"Finished backup run: {self.current_run.run_id} ({status.value})")
        self.current_run = None
    
    def update_run_stats(self, files_processed: int = None, files_skipped: int = None, 
                        total_size: int = None, archive_path: str = None,
                        commit_hash: str = None, github_pushed: bool = None) -> None:
        """更新运行统计信息"""
        if not self.current_run:
            return
        
        if files_processed is not None:
            self.current_run.files_processed = files_processed
        if files_skipped is not None:
            self.current_run.files_skipped = files_skipped
        if total_size is not None:
            self.current_run.total_size = total_size
        if archive_path is not None:
            self.current_run.archive_path = archive_path
        if commit_hash is not None:
            self.current_run.commit_hash = commit_hash
        if github_pushed is not None:
            self.current_run.github_pushed = github_pushed
    
    def _save_run(self, run_info: RunInfo) -> None:
        """保存运行信息到JSON文件"""
        filename = f"{run_info.run_id}.json"
        filepath = self.state_dir / filename
        
        try:
            with open(filepath, 'w') as f:
                json.dump(run_info.to_dict(), f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save run info: {e}")
    
    def get_recent_runs(self, limit: int = 10) -> List[RunInfo]:
        """获取最近的运行记录"""
        runs = []
        
        try:
            # 获取所有JSON文件
            json_files = sorted(
                self.state_dir.glob("*.json"),
                key=lambda x: x.stat().st_mtime,
                reverse=True
            )
            
            for json_file in json_files[:limit]:
                if json_file.name == 'backup.lock':
                    continue
                    
                try:
                    with open(json_file, 'r') as f:
                        data = json.load(f)
                    runs.append(RunInfo.from_dict(data))
                except Exception as e:
                    logger.warning(f"Failed to load run info from {json_file}: {e}")
            
        except Exception as e:
            logger.error(f"Failed to get recent runs: {e}")
        
        return runs
    
    def get_stats_summary(self, limit: int = 10) -> Dict[str, Any]:
        """获取统计摘要"""
        runs = self.get_recent_runs(limit)
        
        if not runs:
            return {
                'total_runs': 0,
                'successful_runs': 0,
                'failed_runs': 0,
                'success_rate': 0.0,
                'average_duration': 0.0,
                'total_files': 0,
                'total_size_mb': 0.0,
                'last_run': None,
                'recent_errors': []
            }
        
        successful_runs = [r for r in runs if r.status == RunStatus.SUCCESS]
        failed_runs = [r for r in runs if r.status == RunStatus.FAILED]
        
        # 计算平均时长
        durations = [r.duration for r in runs if r.duration is not None]
        avg_duration = sum(durations) / len(durations) if durations else 0.0
        
        return {
            'total_runs': len(runs),
            'successful_runs': len(successful_runs),
            'failed_runs': len(failed_runs),
            'success_rate': len(successful_runs) / len(runs) * 100 if runs else 0.0,
            'average_duration': round(avg_duration, 2),
            'total_files': sum(r.files_processed for r in successful_runs),
            'total_size_mb': round(sum(r.total_size_mb for r in successful_runs), 2),
            'last_run': runs[0].to_dict() if runs else None,
            'recent_errors': [r.error_message for r in failed_runs[:3] if r.error_message]
        }
    
    def cleanup_old_runs(self, keep_days: int = 30) -> None:
        """清理旧的运行记录"""
        try:
            cutoff_time = time.time() - (keep_days * 24 * 60 * 60)
            
            for json_file in self.state_dir.glob("*.json"):
                if json_file.name == 'backup.lock':
                    continue
                    
                if json_file.stat().st_mtime < cutoff_time:
                    json_file.unlink()
                    logger.debug(f"Removed old run file: {json_file}")
                    
        except Exception as e:
            logger.error(f"Failed to cleanup old runs: {e}")
    
    def get_active_backup_pid(self) -> Optional[int]:
        """获取当前活动的备份进程PID"""
        try:
            if self.lock_file.exists():
                with open(self.lock_file, 'r') as f:
                    data = json.load(f)
                
                pid = data.get('pid')
                if pid and self._is_process_running(pid):
                    return pid
                else:
                    # 清理过期的锁文件
                    self.lock_file.unlink()
                    return None
            return None
        except Exception as e:
            logger.error(f"Failed to get active backup PID: {e}")
            return None
    
    def kill_backup_process(self, pid: int) -> bool:
        """终止备份进程"""
        try:
            import signal
            os.kill(pid, signal.SIGTERM)
            logger.info(f"Sent SIGTERM to backup process {pid}")
            
            # 等待一段时间后检查是否还在运行
            import time
            time.sleep(2)
            
            if self._is_process_running(pid):
                # 如果还在运行，发送SIGKILL强制终止
                os.kill(pid, signal.SIGKILL)
                logger.warning(f"Sent SIGKILL to backup process {pid}")
            
            # 清理锁文件
            if self.lock_file.exists():
                self.lock_file.unlink()
            
            return True
            
        except ProcessLookupError:
            logger.info(f"Process {pid} already terminated")
            return True
        except Exception as e:
            logger.error(f"Failed to kill backup process {pid}: {e}")
            return False


# 全局状态管理器实例
state_manager = StateManager()