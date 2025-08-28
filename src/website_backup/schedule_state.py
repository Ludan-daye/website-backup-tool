import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Dict, Any
from dataclasses import dataclass, asdict
import logging

logger = logging.getLogger(__name__)


@dataclass
class ScheduleState:
    """调度运行时状态"""
    enabled: bool
    cron: Optional[str]
    timezone: str
    next_run_time: Optional[datetime] = None
    last_run_time: Optional[datetime] = None
    effective_cron: Optional[str] = None
    source: str = "config"  # config | runtime
    jitter_sec: int = 0
    misfire_policy: str = "skip"
    misfire_grace_time: int = 60
    max_instances: int = 1
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于JSON序列化）"""
        data = asdict(self)
        # 转换datetime为ISO字符串
        if self.next_run_time:
            data['next_run_time'] = self.next_run_time.isoformat()
        if self.last_run_time:
            data['last_run_time'] = self.last_run_time.isoformat()
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ScheduleState':
        """从字典创建（用于JSON反序列化）"""
        # 转换ISO字符串为datetime
        if 'next_run_time' in data and data['next_run_time']:
            data['next_run_time'] = datetime.fromisoformat(data['next_run_time'])
        if 'last_run_time' in data and data['last_run_time']:
            data['last_run_time'] = datetime.fromisoformat(data['last_run_time'])
        
        return cls(**data)


class ScheduleStateManager:
    """调度状态管理器"""
    
    def __init__(self, state_dir: Path = Path("runs")):
        self.state_dir = state_dir
        self.state_dir.mkdir(exist_ok=True)
        self.state_file = self.state_dir / "schedule_state.json"
        self.update_file = self.state_dir / "schedule_update.json"
        self.current_state: Optional[ScheduleState] = None
    
    def load_state(self) -> Optional[ScheduleState]:
        """加载调度状态"""
        try:
            if self.state_file.exists():
                with open(self.state_file, 'r') as f:
                    data = json.load(f)
                self.current_state = ScheduleState.from_dict(data)
                return self.current_state
        except Exception as e:
            logger.warning(f"Failed to load schedule state: {e}")
        
        return None
    
    def save_state(self, state: ScheduleState) -> bool:
        """保存调度状态"""
        try:
            with open(self.state_file, 'w') as f:
                json.dump(state.to_dict(), f, indent=2)
            
            self.current_state = state
            logger.info(f"Schedule state saved: enabled={state.enabled}, cron={state.cron}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to save schedule state: {e}")
            return False
    
    def get_effective_state(self, config_schedule=None) -> ScheduleState:
        """获取有效的调度状态（runtime优先，否则用config）"""
        runtime_state = self.load_state()
        
        if runtime_state and runtime_state.source == "runtime":
            # 使用运行时状态
            return runtime_state
        elif config_schedule:
            # 使用配置状态
            return ScheduleState(
                enabled=config_schedule.enabled,
                cron=config_schedule.cron,
                timezone=config_schedule.timezone,
                jitter_sec=config_schedule.jitter_sec,
                misfire_policy=config_schedule.misfire_policy,
                misfire_grace_time=config_schedule.misfire_grace_time,
                max_instances=config_schedule.max_instances,
                source="config"
            )
        elif runtime_state:
            # 使用保存的状态
            return runtime_state
        else:
            # 默认状态
            return ScheduleState(
                enabled=False,
                cron=None,
                timezone="UTC",
                source="config"
            )
    
    def update_runtime_state(self, **kwargs) -> bool:
        """更新运行时状态"""
        current = self.get_effective_state()
        
        # 更新字段
        for key, value in kwargs.items():
            if hasattr(current, key):
                setattr(current, key, value)
        
        # 标记为运行时状态
        current.source = "runtime"
        
        return self.save_state(current)
    
    def write_update_request(self, update_data: Dict[str, Any]) -> bool:
        """写入更新请求文件（用于守护进程热加载）"""
        try:
            update_data['timestamp'] = datetime.now(timezone.utc).isoformat()
            update_data['pid'] = os.getpid()
            
            with open(self.update_file, 'w') as f:
                json.dump(update_data, f, indent=2)
            
            logger.info(f"Schedule update request written: {update_data}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to write update request: {e}")
            return False
    
    def read_update_request(self) -> Optional[Dict[str, Any]]:
        """读取更新请求（守护进程用）"""
        try:
            if self.update_file.exists():
                with open(self.update_file, 'r') as f:
                    data = json.load(f)
                return data
        except Exception as e:
            logger.warning(f"Failed to read update request: {e}")
        
        return None
    
    def clear_update_request(self) -> None:
        """清理更新请求文件"""
        try:
            if self.update_file.exists():
                self.update_file.unlink()
        except Exception as e:
            logger.warning(f"Failed to clear update request: {e}")
    
    def is_daemon_running(self) -> bool:
        """检查守护进程是否在运行"""
        from .state import state_manager
        return state_manager.lock_file.exists()
    
    def get_daemon_pid(self) -> Optional[int]:
        """获取守护进程PID"""
        from .state import state_manager
        try:
            if state_manager.lock_file.exists():
                with open(state_manager.lock_file, 'r') as f:
                    data = json.load(f)
                return data.get('pid')
        except:
            pass
        return None


# 全局调度状态管理器实例
schedule_state_manager = ScheduleStateManager()