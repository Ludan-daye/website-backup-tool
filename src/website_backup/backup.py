import os
import shutil
import tarfile
import zipfile
import tempfile
from pathlib import Path
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime
import logging

from .scanner import MultiPathScanner, FileInfo, ScanStats
from .config import AppConfig
from .github_client import GitHubClient, GitHubResult
from .state import state_manager
from .incremental import create_incremental_manager, ChangeSummary, IncrementalStateManager
from .database_backup import DatabaseDumpExecutor

logger = logging.getLogger(__name__)


@dataclass
class BackupResult:
    """备份结果"""
    success: bool
    files_processed: int
    total_size: int
    archive_path: Optional[Path] = None
    error_message: Optional[str] = None
    github_result: Optional[GitHubResult] = None
    change_summary: Optional[ChangeSummary] = None
    skipped_no_changes: bool = False
    database_results: Optional[List] = None  # List of DatabaseDumpResult
    
    @property
    def total_size_mb(self) -> float:
        return round(self.total_size / 1024 / 1024, 2)


class BackupExecutor:
    """备份执行器"""
    
    def __init__(self, config: AppConfig):
        self.config = config
        self.scanner = MultiPathScanner(
            include_patterns=config.backup.include,
            exclude_patterns=config.backup.exclude,
            max_file_size_mb=getattr(config.backup, 'max_file_size_mb', 100.0)
        )
        # 将配置传递给scanner
        if hasattr(self.scanner, 'scanner'):
            scanner = self.scanner.scanner
            scanner.follow_symlinks = getattr(config.backup, 'follow_symlinks', False)
            scanner.include_hidden = getattr(config.backup, 'include_hidden', True)
            scanner.cross_filesystem = getattr(config.backup, 'cross_filesystem', False)
        
        # 创建增量备份管理器
        self.incremental_manager = create_incremental_manager(config.backup.incremental)
    
    def create_backup(self, dry_run: bool = False, push_to_github: bool = True) -> BackupResult:
        """创建备份"""
        # Acquire lock for real backups
        if not dry_run and not state_manager.acquire_lock():
            error_msg = "Another backup process is already running"
            logger.error(error_msg)
            return BackupResult(
                success=False,
                files_processed=0,
                total_size=0,
                error_message=error_msg
            )
        
        try:
            # 扫描文件
            logger.info("Starting file scan...")
            files_by_path, stats = self.scanner.scan_paths(self.config.backup.paths)
            
            # 获取所有文件列表用于增量分析
            all_files = []
            for files in files_by_path.values():
                all_files.extend(files)
            
            # 增量备份分析
            change_summary = None
            if self.incremental_manager:
                change_summary = self.incremental_manager.analyze_changes(all_files)
                
                # 检查是否应该跳过备份
                if self.incremental_manager.should_skip_backup(change_summary):
                    logger.info("No changes detected, skipping backup")
                    return BackupResult(
                        success=True,
                        files_processed=0,
                        total_size=0,
                        change_summary=change_summary,
                        skipped_no_changes=True
                    )
            
            # 执行数据库备份
            db_backup_results = []
            if self.config.database.enabled and not dry_run:
                logger.info("Starting database backup...")
                try:
                    # 创建临时目录和输出目录
                    with tempfile.TemporaryDirectory() as temp_dir:
                        output_dir = Path("db_backups") / datetime.now().strftime("%Y%m%d")
                        output_dir.mkdir(parents=True, exist_ok=True)
                        
                        # 创建数据库备份执行器
                        db_executor = DatabaseDumpExecutor(
                            temp_dir=Path(temp_dir),
                            output_dir=output_dir,
                            run_id=f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
                        )
                        
                        # 执行数据库备份
                        db_backup_results = db_executor.backup_all_databases(self.config.database.items)
                        
                        if db_backup_results:
                            successful_backups = [r for r in db_backup_results if r.success]
                            logger.info(f"Database backup completed: {len(successful_backups)}/{len(db_backup_results)} databases backed up successfully")
                        else:
                            logger.warning("No database backup results returned")
                            
                except Exception as e:
                    logger.error(f"Database backup failed: {e}")
                    db_backup_results = []
            
            if dry_run:
                return self._create_dry_run_result(files_by_path, stats, push_to_github, change_summary, db_backup_results)
            
            # 执行实际备份（支持新的mode配置）
            backup_mode = getattr(self.config.backup, 'mode', 'archive')
            if backup_mode == 'archive' or (backup_mode != 'tree' and getattr(self.config.backup, 'compress', True)):
                result = self._create_archive_backup(files_by_path, stats, db_backup_results)
            else:
                result = self._create_tree_backup(files_by_path, stats, db_backup_results)
            
            # 更新增量备份状态
            if self.incremental_manager and result.success:
                self.incremental_manager.update_file_index(all_files)
            
            # 设置变更摘要和数据库结果
            result.change_summary = change_summary
            result.database_results = db_backup_results
            
            # 如果本地备份成功且需要推送到GitHub
            if result.success and push_to_github:
                # 生成包含变更摘要的提交消息
                commit_message = self._generate_commit_message(change_summary)
                github_result = self._push_to_github(result.archive_path, commit_message)
                result.github_result = github_result
                
                # 更新最后提交信息
                if self.incremental_manager and github_result.success:
                    self.incremental_manager.update_last_commit(
                        branch=self.config.github.branch,
                        mode=backup_mode,
                        commit_hash=getattr(github_result, 'commit_hash', None)
                    )
                
                # 如果GitHub推送失败，更新整体结果
                if not github_result.success:
                    result.success = False
                    result.error_message = f"Local backup succeeded but GitHub push failed: {github_result.message}"
            
            # 保存增量备份状态
            if self.incremental_manager and result.success:
                self.incremental_manager.save_state()
            
            return result
                
        except Exception as e:
            logger.error(f"Backup failed: {e}")
            return BackupResult(
                success=False,
                files_processed=0,
                total_size=0,
                error_message=str(e)
            )
        finally:
            # Always release lock for real backups
            if not dry_run:
                state_manager.release_lock()
    
    def _create_dry_run_result(self, files_by_path: Dict[str, List[FileInfo]], stats: ScanStats, push_to_github: bool, change_summary: Optional[ChangeSummary] = None, db_backup_results = None) -> BackupResult:
        """创建dry-run结果"""
        result = BackupResult(
            success=True,
            files_processed=stats.included_files,
            total_size=stats.included_size,
            change_summary=change_summary,
            database_results=db_backup_results
        )
        
        # 在dry-run模式下也验证GitHub配置
        if push_to_github:
            github_client = GitHubClient(
                self.config.github.repo,
                self.config.github.branch,
                self.config.github.token
            )
            github_result = github_client.validate_credentials()
            result.github_result = github_result
        
        return result
    
    def _create_archive_backup(self, files_by_path: Dict[str, List[FileInfo]], stats: ScanStats, db_backup_results = None) -> BackupResult:
        """创建归档备份（tar/zip）"""
        # 创建临时目录
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            
            # 确定归档格式和文件名
            timestamp = self._get_timestamp()
            if hasattr(self.config.backup, 'compress') and self.config.backup.compress == "zip":
                archive_name = f"backup_{timestamp}.zip"
                archive_path = temp_path / archive_name
                return self._create_zip_archive(files_by_path, archive_path, stats)
            else:
                # 默认使用tar.gz
                archive_name = f"backup_{timestamp}.tar.gz"
                archive_path = temp_path / archive_name
                return self._create_tar_archive(files_by_path, archive_path, stats, db_backup_results)
    
    def _create_tar_archive(self, files_by_path: Dict[str, List[FileInfo]], archive_path: Path, stats: ScanStats, db_backup_results = None) -> BackupResult:
        """创建tar.gz归档"""
        logger.info(f"Creating tar.gz archive: {archive_path}")
        
        try:
            with tarfile.open(archive_path, 'w:gz') as tar:
                files_processed = 0
                
                for base_path, files in files_by_path.items():
                    base_name = Path(base_path).name
                    
                    for file_info in files:
                        # 在归档中的路径
                        arcname = f"{base_name}/{file_info.relative_path}"
                        
                        try:
                            tar.add(file_info.path, arcname=arcname)
                            files_processed += 1
                            
                            if files_processed % 100 == 0:
                                logger.info(f"Processed {files_processed} files...")
                                
                        except Exception as e:
                            logger.warning(f"Failed to add file {file_info.relative_path}: {e}")
                
                # 添加数据库备份文件
                if db_backup_results:
                    successful_backups = [r for r in db_backup_results if r.success and r.output_path and r.output_path.exists()]
                    logger.info(f"Adding {len(successful_backups)} database backup files to archive...")
                    
                    for db_result in successful_backups:
                        try:
                            arcname = f"database/{db_result.output_path.name}"
                            tar.add(db_result.output_path, arcname=arcname)
                            files_processed += 1
                            logger.info(f"Added database file: {db_result.output_path.name}")
                        except Exception as e:
                            logger.warning(f"Failed to add database file {db_result.output_path}: {e}")
            
            # 将归档文件移动到最终位置
            final_archive_path = self._get_output_path() / archive_path.name
            shutil.move(str(archive_path), str(final_archive_path))
            
            logger.info(f"Archive created successfully: {final_archive_path}")
            return BackupResult(
                success=True,
                files_processed=files_processed,
                total_size=stats.included_size,
                archive_path=final_archive_path
            )
            
        except Exception as e:
            logger.error(f"Failed to create tar archive: {e}")
            return BackupResult(
                success=False,
                files_processed=0,
                total_size=0,
                error_message=str(e)
            )
    
    def _create_zip_archive(self, files_by_path: Dict[str, List[FileInfo]], archive_path: Path, stats: ScanStats) -> BackupResult:
        """创建zip归档"""
        logger.info(f"Creating zip archive: {archive_path}")
        
        try:
            with zipfile.ZipFile(archive_path, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                files_processed = 0
                
                for base_path, files in files_by_path.items():
                    base_name = Path(base_path).name
                    
                    for file_info in files:
                        # 在归档中的路径
                        arcname = f"{base_name}/{file_info.relative_path}"
                        
                        try:
                            zip_file.write(file_info.path, arcname=arcname)
                            files_processed += 1
                            
                            if files_processed % 100 == 0:
                                logger.info(f"Processed {files_processed} files...")
                                
                        except Exception as e:
                            logger.warning(f"Failed to add file {file_info.relative_path}: {e}")
            
            # 将归档文件移动到最终位置
            final_archive_path = self._get_output_path() / archive_path.name
            shutil.move(str(archive_path), str(final_archive_path))
            
            logger.info(f"Archive created successfully: {final_archive_path}")
            return BackupResult(
                success=True,
                files_processed=files_processed,
                total_size=stats.included_size,
                archive_path=final_archive_path
            )
            
        except Exception as e:
            logger.error(f"Failed to create zip archive: {e}")
            return BackupResult(
                success=False,
                files_processed=0,
                total_size=0,
                error_message=str(e)
            )
    
    def _create_tree_backup(self, files_by_path: Dict[str, List[FileInfo]], stats: ScanStats, db_backup_results = None) -> BackupResult:
        """创建树形文件备份（不压缩，保持目录结构）"""
        logger.info("Creating tree backup...")
        
        try:
            backup_dir = self._get_output_path() / f"backup_{self._get_timestamp()}"
            backup_dir.mkdir(parents=True, exist_ok=True)
            
            files_processed = 0
            
            for base_path, files in files_by_path.items():
                base_name = Path(base_path).name
                target_base_dir = backup_dir / base_name
                
                for file_info in files:
                    # 目标路径
                    target_path = target_base_dir / file_info.relative_path
                    target_path.parent.mkdir(parents=True, exist_ok=True)
                    
                    try:
                        shutil.copy2(file_info.path, target_path)
                        files_processed += 1
                        
                        if files_processed % 100 == 0:
                            logger.info(f"Copied {files_processed} files...")
                            
                    except Exception as e:
                        logger.warning(f"Failed to copy file {file_info.relative_path}: {e}")
            
            # 复制数据库备份文件
            if db_backup_results:
                successful_backups = [r for r in db_backup_results if r.success and r.output_path and r.output_path.exists()]
                logger.info(f"Copying {len(successful_backups)} database backup files...")
                db_target_dir = backup_dir / "database"
                db_target_dir.mkdir(parents=True, exist_ok=True)
                
                for db_result in successful_backups:
                    try:
                        target_path = db_target_dir / db_result.output_path.name
                        shutil.copy2(db_result.output_path, target_path)
                        files_processed += 1
                        logger.info(f"Copied database file: {db_result.output_path.name}")
                    except Exception as e:
                        logger.warning(f"Failed to copy database file {db_result.output_path}: {e}")
            
            logger.info(f"Tree backup created successfully: {backup_dir}")
            return BackupResult(
                success=True,
                files_processed=files_processed,
                total_size=stats.included_size,
                archive_path=backup_dir
            )
            
        except Exception as e:
            logger.error(f"Failed to create tree backup: {e}")
            return BackupResult(
                success=False,
                files_processed=0,
                total_size=0,
                error_message=str(e)
            )
    
    def _get_output_path(self) -> Path:
        """获取输出目录"""
        output_dir_name = getattr(self.config.backup, 'output_dir', 'backups')
        output_dir = Path(output_dir_name)
        output_dir.mkdir(exist_ok=True)
        return output_dir
    
    def _get_timestamp(self) -> str:
        """获取时间戳"""
        from datetime import datetime
        template = getattr(self.config.backup, 'archive_name_template', 'backup_{timestamp}')
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        if '{timestamp}' in template:
            return template.replace('{timestamp}', timestamp)
        else:
            return timestamp
    
    def print_scan_summary(self, files_by_path: Dict[str, List[FileInfo]], stats: ScanStats, dry_run: bool = False, change_summary: Optional[ChangeSummary] = None):
        """打印扫描摘要"""
        from click import echo, style
        
        # 总体统计
        echo(f"\n📊 Scan Summary:")
        echo(f"   📁 Paths scanned: {len(files_by_path)}")
        echo(f"   📄 Files found: {style(str(stats.total_files), fg='cyan')} ({stats.total_size_mb}MB total)")
        echo(f"   ✅ Files included: {style(str(stats.included_files), fg='green', bold=True)} ({stats.included_size_mb}MB)")
        
        # 详细的跳过统计
        total_skipped = stats.total_skipped
        if total_skipped > 0:
            echo(f"   ⚠️  Files skipped: {style(str(total_skipped), fg='yellow')} ({stats.skipped_size_mb}MB)")
            if stats.skipped_by_backupignore > 0:
                echo(f"      🚫 .backupignore: {stats.skipped_by_backupignore}")
            if stats.skipped_by_exclude > 0:
                echo(f"      ❌ exclude patterns: {stats.skipped_by_exclude}")
            if stats.skipped_by_include > 0:
                echo(f"      🔍 include patterns: {stats.skipped_by_include}")
            if stats.skipped_hidden_files > 0:
                echo(f"      🙈 hidden files: {stats.skipped_hidden_files}")
            if stats.skipped_symlinks > 0:
                echo(f"      🔗 symlinks: {stats.skipped_symlinks}")
            if stats.skipped_filesystem > 0:
                echo(f"      💿 filesystem boundary: {stats.skipped_filesystem}")
            if stats.skipped_large_files > 0:
                echo(f"      📏 large files: {stats.skipped_large_files}")
            if stats.skipped_other > 0:
                echo(f"      ❓ other reasons: {stats.skipped_other}")
        
        # 按路径详细信息
        echo(f"\n📂 Files by path:")
        for base_path, files in files_by_path.items():
            file_count = len(files)
            total_size = sum(f.size for f in files)
            echo(f"   {base_path}: {file_count} files ({total_size / 1024 / 1024:.1f}MB)")
        
        # 大文件警告
        if stats.large_files:
            echo(f"\n⚠️  Large files (>10MB):")
            for file_info in stats.large_files[:5]:  # 只显示前5个最大的文件
                echo(f"   {file_info.relative_path}: {file_info.size_mb}MB")
            if len(stats.large_files) > 5:
                echo(f"   ... and {len(stats.large_files) - 5} more large files")
        
        # 增量备份信息
        if change_summary is not None:
            echo(f"\n📊 Incremental Analysis:")
            if change_summary.has_changes:
                echo(f"   {style('Changes detected:', fg='yellow', bold=True)} {change_summary}")
            else:
                echo(f"   {style('No changes detected', fg='green', bold=True)} - backup may be skipped")
        
        # 文件类型统计
        self._print_file_type_stats(files_by_path)
        
        if dry_run:
            echo(f"\n🔍 DRY RUN - No files were actually processed")
        else:
            echo(f"\n🚀 Ready to backup {stats.included_files} files")
    
    def _print_file_type_stats(self, files_by_path: Dict[str, List[FileInfo]]):
        """打印文件类型统计"""
        from collections import defaultdict
        from click import echo
        
        type_stats = defaultdict(lambda: {'count': 0, 'size': 0})
        
        for files in files_by_path.values():
            for file_info in files:
                ext = file_info.path.suffix.lower() or 'no_ext'
                type_stats[ext]['count'] += 1
                type_stats[ext]['size'] += file_info.size
        
        # 按文件数量排序
        sorted_types = sorted(type_stats.items(), key=lambda x: x[1]['count'], reverse=True)
        
        if sorted_types:
            echo(f"\n📈 File types:")
            for ext, stats in sorted_types[:10]:  # 显示前10种文件类型
                size_mb = stats['size'] / 1024 / 1024
                echo(f"   {ext}: {stats['count']} files ({size_mb:.1f}MB)")
            
            if len(sorted_types) > 10:
                echo(f"   ... and {len(sorted_types) - 10} more file types")
    
    def _generate_commit_message(self, change_summary: Optional[ChangeSummary] = None) -> str:
        """生成提交消息"""
        timestamp = self._get_timestamp()
        base_message = f"Backup {timestamp}\n\nAutomated backup created by website-backup tool"
        
        if self.incremental_manager and change_summary:
            return self.incremental_manager.format_commit_message(base_message, change_summary)
        
        return base_message
    
    def _push_to_github(self, backup_path: Path, commit_message: Optional[str] = None) -> GitHubResult:
        """推送备份到GitHub"""
        logger.info("Starting GitHub push...")
        
        try:
            # 创建GitHub客户端
            github_client = GitHubClient(
                self.config.github.repo,
                self.config.github.branch,
                self.config.github.token
            )
            
            # 验证凭证
            validation_result = github_client.validate_credentials()
            if not validation_result.success:
                return validation_result
            
            # 设置本地仓库
            workspace_dir = Path.cwd()
            setup_result = github_client.setup_local_repo(workspace_dir)
            if not setup_result.success:
                return setup_result
            
            # 使用传入的提交信息，或生成默认的
            if commit_message is None:
                timestamp = self._get_timestamp()
                commit_message = f"Backup {timestamp}\n\nAutomated backup created by website-backup tool"
            
            # 推送备份
            push_result = github_client.push_backup(backup_path, commit_message)
            
            # 清理（可选，保留本地仓库以加速后续操作）
            # github_client.cleanup()
            
            return push_result
            
        except Exception as e:
            logger.error(f"GitHub push failed: {e}")
            return GitHubResult(
                success=False,
                message=f"Unexpected error during GitHub push: {e}"
            )