import os
import fnmatch
from pathlib import Path
from typing import List, Set, Dict, Tuple
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class FileInfo:
    """文件信息"""
    path: Path
    relative_path: str
    size: int
    is_directory: bool = False
    
    def __post_init__(self):
        self.size_mb = round(self.size / 1024 / 1024, 2)


@dataclass
class ScanStats:
    """扫描统计信息"""
    total_files: int = 0
    total_directories: int = 0
    total_size: int = 0
    
    # 分类统计
    included_files: int = 0
    included_size: int = 0
    
    # 跳过原因统计
    skipped_by_backupignore: int = 0
    skipped_by_exclude: int = 0
    skipped_by_include: int = 0
    skipped_large_files: int = 0
    skipped_hidden_files: int = 0
    skipped_symlinks: int = 0
    skipped_filesystem: int = 0
    skipped_other: int = 0
    
    # 大小统计
    skipped_size: int = 0
    large_files: List[FileInfo] = None
    
    def __post_init__(self):
        if self.large_files is None:
            self.large_files = []
    
    @property
    def total_size_mb(self) -> float:
        return round(self.total_size / 1024 / 1024, 2)
    
    @property
    def included_size_mb(self) -> float:
        return round(self.included_size / 1024 / 1024, 2)
    
    @property
    def skipped_size_mb(self) -> float:
        return round(self.skipped_size / 1024 / 1024, 2)
    
    @property
    def total_skipped(self) -> int:
        return (self.skipped_by_backupignore + self.skipped_by_exclude + 
                self.skipped_by_include + self.skipped_large_files + 
                self.skipped_hidden_files + self.skipped_symlinks + 
                self.skipped_filesystem + self.skipped_other)


class FileScanner:
    """文件扫描器"""
    
    def __init__(self, 
                 include_patterns: List[str] = None,
                 exclude_patterns: List[str] = None,
                 max_file_size_mb: float = 100.0,
                 follow_symlinks: bool = False,
                 include_hidden: bool = True,
                 cross_filesystem: bool = False):
        self.include_patterns = include_patterns or ["*"]
        self.exclude_patterns = exclude_patterns or []
        self.max_file_size = max_file_size_mb * 1024 * 1024  # 转换为字节
        self.follow_symlinks = follow_symlinks
        self.include_hidden = include_hidden
        self.cross_filesystem = cross_filesystem
        self.backupignore_patterns: Set[str] = set()
        self.source_filesystems: Set[int] = set()
    
    def load_backupignore(self, base_path: Path) -> None:
        """加载 .backupignore 文件"""
        ignore_file = base_path / ".backupignore"
        if ignore_file.exists():
            try:
                with open(ignore_file, 'r', encoding='utf-8') as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith('#'):
                            self.backupignore_patterns.add(line)
                logger.info(f"Loaded {len(self.backupignore_patterns)} patterns from {ignore_file}")
            except Exception as e:
                logger.warning(f"Failed to load .backupignore from {ignore_file}: {e}")
    
    def should_include_file(self, file_path: Path, relative_path: str) -> Tuple[bool, str, str]:
        """检查文件是否应该包含在备份中
        
        Returns:
            (should_include, reason, skip_category)
            skip_category: backupignore, exclude, include, hidden, symlink, filesystem, large, other
        """
        filename = file_path.name
        
        # 1. 检查隐藏文件 (文件系统级别检查)
        if not self.include_hidden and filename.startswith('.'):
            return False, "hidden file", "hidden"
        
        # 2. 检查符号链接
        if file_path.is_symlink() and not self.follow_symlinks:
            return False, "symbolic link", "symlink"
        
        # 3. 检查文件系统边界
        if not self.cross_filesystem and hasattr(file_path, 'stat'):
            try:
                file_stat = file_path.stat()
                if self.source_filesystems and file_stat.st_dev not in self.source_filesystems:
                    return False, "crosses filesystem boundary", "filesystem"
            except (OSError, AttributeError):
                pass
        
        # 4. 规则优先级: .backupignore > exclude > include
        # 4.1 检查 .backupignore 模式 (最高优先级)
        for pattern in self.backupignore_patterns:
            if fnmatch.fnmatch(relative_path, pattern) or fnmatch.fnmatch(filename, pattern):
                return False, f"matches .backupignore pattern: {pattern}", "backupignore"
        
        # 4.2 检查 exclude 模式 (第二优先级)
        for pattern in self.exclude_patterns:
            if fnmatch.fnmatch(relative_path, pattern) or fnmatch.fnmatch(filename, pattern):
                return False, f"matches exclude pattern: {pattern}", "exclude"
        
        # 4.3 检查 include 模式 (最低优先级)
        if self.include_patterns != ["*"]:
            for pattern in self.include_patterns:
                if fnmatch.fnmatch(relative_path, pattern) or fnmatch.fnmatch(filename, pattern):
                    break
            else:
                return False, "doesn't match any include pattern", "include"
        
        return True, "", ""
    
    def scan_directory(self, base_path: Path) -> Tuple[List[FileInfo], ScanStats]:
        """扫描目录，返回文件列表和统计信息"""
        if not base_path.exists():
            raise ValueError(f"Directory does not exist: {base_path}")
        
        # 加载 .backupignore
        self.load_backupignore(base_path)
        
        files = []
        stats = ScanStats()
        
        logger.info(f"Scanning directory: {base_path}")
        
        # 记录源文件系统信息用于边界检查
        if not self.cross_filesystem:
            try:
                base_stat = base_path.stat()
                self.source_filesystems.add(base_stat.st_dev)
            except OSError:
                pass
        
        try:
            # 遍历目录
            for root, dirs, filenames in os.walk(base_path, followlinks=self.follow_symlinks):
                root_path = Path(root)
                
                # 过滤目录（就地修改 dirs 列表以影响 os.walk 的行为）
                dirs[:] = [d for d in dirs if self._should_include_directory(root_path / d, base_path)]
                
                # 处理文件
                for filename in filenames:
                    file_path = root_path / filename
                    relative_path = str(file_path.relative_to(base_path))
                    
                    try:
                        # 获取文件大小
                        file_stat = file_path.stat()
                        file_size = file_stat.st_size
                        
                        # 统计总体信息
                        stats.total_files += 1
                        stats.total_size += file_size
                        
                        # 检查是否应该包含
                        should_include, reason, skip_category = self.should_include_file(file_path, relative_path)
                        
                        if should_include:
                            # 检查文件大小限制
                            if file_size > self.max_file_size:
                                stats.skipped_large_files += 1
                                stats.skipped_size += file_size
                                logger.warning(f"Skipping large file ({file_size / 1024 / 1024:.1f}MB): {relative_path}")
                                continue
                            
                            # 添加到文件列表
                            file_info = FileInfo(
                                path=file_path,
                                relative_path=relative_path,
                                size=file_size
                            )
                            files.append(file_info)
                            stats.included_files += 1
                            stats.included_size += file_size
                            
                            # 记录大文件（超过10MB但小于限制）
                            if file_size > 10 * 1024 * 1024:
                                stats.large_files.append(file_info)
                        else:
                            # 按类别统计跳过的文件
                            if skip_category == "backupignore":
                                stats.skipped_by_backupignore += 1
                            elif skip_category == "exclude":
                                stats.skipped_by_exclude += 1
                            elif skip_category == "include":
                                stats.skipped_by_include += 1
                            elif skip_category == "hidden":
                                stats.skipped_hidden_files += 1
                            elif skip_category == "symlink":
                                stats.skipped_symlinks += 1
                            elif skip_category == "filesystem":
                                stats.skipped_filesystem += 1
                            else:
                                stats.skipped_other += 1
                            
                            stats.skipped_size += file_size
                            logger.debug(f"Skipping file ({reason}): {relative_path}")
                            
                    except (OSError, PermissionError) as e:
                        stats.skipped_other += 1
                        logger.warning(f"Cannot access file {relative_path}: {e}")
        
        except Exception as e:
            logger.error(f"Error scanning directory {base_path}: {e}")
            raise
        
        # 对文件按路径排序
        files.sort(key=lambda f: f.relative_path)
        stats.large_files.sort(key=lambda f: f.size, reverse=True)
        
        logger.info(f"Scan completed: {stats.included_files}/{stats.total_files} files included, {stats.included_size_mb}/{stats.total_size_mb}MB")
        return files, stats
    
    def _should_include_directory(self, dir_path: Path, base_path: Path) -> bool:
        """检查目录是否应该被扫描"""
        try:
            relative_path = str(dir_path.relative_to(base_path))
            dir_name = dir_path.name
            
            # 检查 .backupignore 模式
            for pattern in self.backupignore_patterns:
                if fnmatch.fnmatch(relative_path, pattern) or fnmatch.fnmatch(dir_name, pattern):
                    return False
            
            # 检查 exclude 模式
            for pattern in self.exclude_patterns:
                if fnmatch.fnmatch(relative_path, pattern) or fnmatch.fnmatch(dir_name, pattern):
                    return False
            
            return True
        except ValueError:
            return False


class MultiPathScanner:
    """多路径扫描器"""
    
    def __init__(self, 
                 include_patterns: List[str] = None,
                 exclude_patterns: List[str] = None,
                 max_file_size_mb: float = 100.0):
        self.scanner = FileScanner(include_patterns, exclude_patterns, max_file_size_mb)
    
    def scan_paths(self, paths: List[str]) -> Tuple[Dict[str, List[FileInfo]], ScanStats]:
        """扫描多个路径"""
        all_files = {}
        combined_stats = ScanStats()
        
        for path_str in paths:
            path = Path(path_str).resolve()
            logger.info(f"Starting scan of: {path}")
            
            try:
                files, stats = self.scanner.scan_directory(path)
                all_files[str(path)] = files
                
                # 合并统计信息
                combined_stats.total_files += stats.total_files
                combined_stats.total_directories += stats.total_directories
                combined_stats.total_size += stats.total_size
                combined_stats.included_files += stats.included_files
                combined_stats.included_size += stats.included_size
                combined_stats.skipped_size += stats.skipped_size
                
                # 合并各种跳过统计
                combined_stats.skipped_by_backupignore += stats.skipped_by_backupignore
                combined_stats.skipped_by_exclude += stats.skipped_by_exclude
                combined_stats.skipped_by_include += stats.skipped_by_include
                combined_stats.skipped_large_files += stats.skipped_large_files
                combined_stats.skipped_hidden_files += stats.skipped_hidden_files
                combined_stats.skipped_symlinks += stats.skipped_symlinks
                combined_stats.skipped_filesystem += stats.skipped_filesystem
                combined_stats.skipped_other += stats.skipped_other
                
                combined_stats.large_files.extend(stats.large_files)
                
            except Exception as e:
                logger.error(f"Failed to scan {path}: {e}")
                raise
        
        # 排序大文件列表
        combined_stats.large_files.sort(key=lambda f: f.size, reverse=True)
        
        return all_files, combined_stats