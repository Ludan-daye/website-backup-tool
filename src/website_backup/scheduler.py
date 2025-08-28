import signal
import sys
import time
from datetime import datetime, timezone
from typing import Optional, Callable
import logging
from pathlib import Path
import random

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.events import EVENT_JOB_EXECUTED, EVENT_JOB_ERROR, EVENT_JOB_MISSED
import pytz

from .config import AppConfig
from .backup import BackupExecutor
from .state import state_manager, RunStatus
from .schedule_state import schedule_state_manager, ScheduleState

logger = logging.getLogger(__name__)


class BackupScheduler:
    """备份调度器"""
    
    def __init__(self, config: AppConfig):
        self.config = config
        self.scheduler: Optional[BlockingScheduler] = None
        self.backup_executor = BackupExecutor(config)
        self.shutdown_requested = False
        
        # 设置信号处理
        signal.signal(signal.SIGTERM, self._signal_handler)
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGHUP, self._reload_signal_handler)
    
    def _signal_handler(self, signum, frame):
        """信号处理器"""
        logger.info(f"Received signal {signum}, initiating graceful shutdown...")
        self.shutdown_requested = True
        if self.scheduler and self.scheduler.running:
            self.scheduler.shutdown(wait=False)
    
    def _reload_signal_handler(self, signum, frame):
        """重载信号处理器（SIGHUP）"""
        logger.info("Received SIGHUP signal, reloading schedule configuration...")
        self._handle_schedule_update()
    
    def start_daemon(self, run_once: bool = False) -> None:
        """启动守护进程"""
        logger.info("Starting backup daemon...")
        
        # 检查调度配置
        if not self.config.schedule.enabled and not run_once:
            logger.error("Scheduling is disabled in configuration")
            return
        
        # 获取执行锁
        if not state_manager.acquire_lock():
            logger.error("Could not acquire backup lock. Another instance may be running.")
            sys.exit(1)
        
        try:
            if run_once:
                # 立即执行一次
                logger.info("Running backup once and exiting...")
                self._execute_backup()
            else:
                # 启动调度器
                self._start_scheduler()
        finally:
            state_manager.release_lock()
    
    def _start_scheduler(self) -> None:
        """启动APScheduler调度器"""
        try:
            # 获取有效的调度状态
            schedule_state = schedule_state_manager.get_effective_state(self.config.schedule)
            
            # 配置时区
            timezone_obj = pytz.timezone(schedule_state.timezone)
            
            # 创建调度器
            self.scheduler = BlockingScheduler(timezone=timezone_obj)
            
            # 添加事件监听器
            self.scheduler.add_listener(self._job_executed, EVENT_JOB_EXECUTED)
            self.scheduler.add_listener(self._job_error, EVENT_JOB_ERROR)
            self.scheduler.add_listener(self._job_missed, EVENT_JOB_MISSED)
            
            # 添加备份任务
            self._add_backup_job(schedule_state)
            
            # 保存初始状态
            self._save_schedule_state(schedule_state)
            
            # 如果配置了启动时运行，立即执行一次
            if self.config.schedule.run_on_start:
                logger.info("Running backup immediately as requested...")
                self.scheduler.add_job(
                    func=self._execute_backup,
                    trigger='date',
                    run_date=datetime.now(timezone_obj),
                    id='startup_backup',
                    name='Startup Backup'
                )
            
            logger.info("Backup scheduler started successfully")
            logger.info(f"Next scheduled backup: {self.scheduler.get_jobs()[0].next_run_time}")
            
            # 启动调度器（阻塞）
            self.scheduler.start()
            
        except KeyboardInterrupt:
            logger.info("Received keyboard interrupt, shutting down...")
        except Exception as e:
            logger.error(f"Scheduler error: {e}")
            raise
        finally:
            self._shutdown_scheduler()
    
    def _shutdown_scheduler(self) -> None:
        """关闭调度器"""
        if self.scheduler and self.scheduler.running:
            logger.info("Shutting down scheduler...")
            self.scheduler.shutdown(wait=True)
            logger.info("Scheduler shutdown complete")
    
    def _get_cron_expression(self) -> Optional[str]:
        """获取cron表达式"""
        # 优先使用新的schedule配置
        if self.config.schedule.cron:
            return self.config.schedule.cron
        
        # 兼容旧的backup.cron配置
        if hasattr(self.config.backup, 'cron') and self.config.backup.cron:
            logger.warning("Using deprecated backup.cron configuration. Please move to schedule.cron")
            return self.config.backup.cron
        
        return None
    
    def _execute_backup(self) -> None:
        """执行备份任务"""
        if self.shutdown_requested:
            logger.info("Shutdown requested, skipping backup execution")
            return
        
        logger.info("Starting scheduled backup...")
        
        # 创建配置摘要
        config_summary = {
            'paths': self.config.backup.paths,
            'compress': self.config.backup.compress,
            'github_repo': self.config.github.repo,
            'github_branch': self.config.github.branch,
            'cron': self._get_cron_expression()
        }
        
        # 开始运行追踪
        run_info = state_manager.start_run(config_summary)
        
        try:
            # 执行备份（如果GitHub token无效则只做本地备份）
            push_to_github = True
            try:
                # 先验证GitHub配置
                from .github_client import GitHubClient
                github_client = GitHubClient(
                    self.config.github.repo,
                    self.config.github.branch,
                    self.config.github.token
                )
                validation_result = github_client.validate_credentials()
                if not validation_result.success:
                    logger.warning(f"GitHub validation failed, doing local backup only: {validation_result.message}")
                    push_to_github = False
            except Exception as e:
                logger.warning(f"GitHub validation error, doing local backup only: {e}")
                push_to_github = False
            
            # 执行备份
            result = self.backup_executor.create_backup(
                dry_run=False,
                push_to_github=push_to_github
            )
            
            # 更新运行统计
            state_manager.update_run_stats(
                files_processed=result.files_processed,
                total_size=result.total_size,
                archive_path=str(result.archive_path) if result.archive_path else None,
                commit_hash=result.github_result.commit_hash if result.github_result else None,
                github_pushed=result.github_result.success if result.github_result else False
            )
            
            if result.success:
                state_manager.finish_run(RunStatus.SUCCESS)
                logger.info(f"Scheduled backup completed successfully: {result.files_processed} files, {result.total_size_mb}MB")
            else:
                state_manager.finish_run(RunStatus.FAILED, result.error_message)
                logger.error(f"Scheduled backup failed: {result.error_message}")
            
        except Exception as e:
            error_msg = f"Backup execution failed: {str(e)}"
            logger.error(error_msg, exc_info=True)
            state_manager.finish_run(RunStatus.FAILED, error_msg)
    
    def _job_executed(self, event):
        """任务执行完成事件"""
        logger.info(f"Job {event.job_id} executed successfully")
    
    def _job_error(self, event):
        """任务执行错误事件"""
        logger.error(f"Job {event.job_id} crashed: {event.exception}")
    
    def _job_missed(self, event):
        """任务错过执行事件"""
        logger.warning(f"Job {event.job_id} missed its scheduled time")
    
    def _add_backup_job(self, schedule_state: ScheduleState) -> None:
        """添加备份任务"""
        if not schedule_state.enabled or not schedule_state.cron:
            logger.info("Backup scheduling is disabled or no cron expression provided")
            return
        
        try:
            # 配置时区
            timezone_obj = pytz.timezone(schedule_state.timezone)
            
            logger.info(f"Adding backup job with cron: {schedule_state.cron}")
            
            # 创建触发器
            trigger = CronTrigger.from_crontab(
                schedule_state.cron,
                timezone=timezone_obj,
                jitter=schedule_state.jitter_sec
            )
            
            # 添加任务
            self.scheduler.add_job(
                func=self._execute_backup,
                trigger=trigger,
                id='backup_job',
                name='Website Backup',
                misfire_grace_time=schedule_state.misfire_grace_time,
                max_instances=schedule_state.max_instances,
                replace_existing=True
            )
            
            # 更新状态中的下次执行时间
            jobs = self.scheduler.get_jobs()
            if jobs:
                schedule_state.next_run_time = jobs[0].next_run_time
                schedule_state.effective_cron = schedule_state.cron
            
        except Exception as e:
            logger.error(f"Failed to add backup job: {e}")
            raise
    
    def _save_schedule_state(self, schedule_state: ScheduleState) -> None:
        """保存调度状态"""
        schedule_state_manager.save_state(schedule_state)
    
    def _handle_schedule_update(self) -> None:
        """处理调度更新请求"""
        try:
            # 读取更新请求
            update_data = schedule_state_manager.read_update_request()
            if not update_data:
                logger.info("No schedule update request found")
                return
            
            logger.info(f"Processing schedule update: {update_data}")
            
            # 获取当前状态
            current_state = schedule_state_manager.get_effective_state(self.config.schedule)
            
            # 应用更新
            updated = False
            for key, value in update_data.items():
                if key in ['enabled', 'cron', 'timezone', 'jitter_sec', 'misfire_policy']:
                    if hasattr(current_state, key) and getattr(current_state, key) != value:
                        logger.info(f"Updating {key}: {getattr(current_state, key)} -> {value}")
                        setattr(current_state, key, value)
                        updated = True
            
            if updated:
                # 移除旧任务
                try:
                    self.scheduler.remove_job('backup_job')
                except:
                    pass
                
                # 添加新任务
                if current_state.enabled and current_state.cron:
                    self._add_backup_job(current_state)
                
                # 保存状态
                current_state.source = "runtime"
                self._save_schedule_state(current_state)
                
                logger.info("Schedule updated successfully")
            else:
                logger.info("No schedule changes detected")
            
            # 清理请求文件
            schedule_state_manager.clear_update_request()
            
        except Exception as e:
            logger.error(f"Failed to handle schedule update: {e}")
    
    def list_jobs(self) -> list:
        """列出调度的任务"""
        if not self.scheduler:
            return []
        
        jobs = []
        for job in self.scheduler.get_jobs():
            jobs.append({
                'id': job.id,
                'name': job.name,
                'next_run': job.next_run_time.isoformat() if job.next_run_time else None,
                'trigger': str(job.trigger)
            })
        return jobs
    
    def validate_cron(self, cron_expr: str) -> bool:
        """验证cron表达式"""
        try:
            # 尝试创建CronTrigger来验证
            CronTrigger.from_crontab(cron_expr)
            return True
        except Exception as e:
            logger.error(f"Invalid cron expression '{cron_expr}': {e}")
            return False


def setup_logging_for_daemon(config: AppConfig) -> None:
    """为守护进程设置日志"""
    log_level = getattr(logging, config.log_level.upper(), logging.INFO)
    
    # 创建格式化器
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # 配置根日志记录器
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    
    # 清除现有处理器
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # 控制台处理器
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)
    
    # 文件处理器
    if config.log_file:
        log_path = Path(config.log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.FileHandler(log_path)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
        
        logger.info(f"Logging to file: {log_path}")
    
    # 减少APScheduler的日志噪音
    logging.getLogger('apscheduler').setLevel(logging.WARNING)
    
    
class ScheduleValidator:
    """调度配置验证器"""
    
    @staticmethod
    def validate_cron(cron_expr: str) -> tuple[bool, str, list]:
        """验证cron表达式，返回(是否有效, 错误信息, 未来执行时间)"""
        try:
            import pytz
            from datetime import datetime, timedelta
            
            # 尝试创建CronTrigger来验证
            trigger = CronTrigger.from_crontab(cron_expr)
            
            # 计算未来5次执行时间
            now = datetime.now(pytz.UTC)
            next_times = []
            current_time = now
            
            for _ in range(5):
                next_time = trigger.get_next_fire_time(None, current_time)
                if next_time:
                    next_times.append(next_time)
                    current_time = next_time + timedelta(seconds=1)
                else:
                    break
            
            return True, "", next_times
            
        except Exception as e:
            return False, str(e), []
    
    @staticmethod
    def validate_timezone(tz_name: str) -> tuple[bool, str, list]:
        """验证时区，返回(是否有效, 错误信息, 候选时区)"""
        try:
            import pytz
            pytz.timezone(tz_name)
            return True, "", []
        except Exception as e:
            # 查找相似的时区
            similar_zones = [tz for tz in pytz.all_timezones if tz_name.lower() in tz.lower()][:5]
            return False, str(e), similar_zones