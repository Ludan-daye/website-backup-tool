import json
import hashlib
import os
from pathlib import Path
from typing import Dict, Optional, Set, Tuple, List
from dataclasses import dataclass, asdict, field
from datetime import datetime
import logging

from .config import IncrementalConfig
from .scanner import FileInfo

logger = logging.getLogger(__name__)


@dataclass
class FileState:
    """文件状态信息"""
    size: int
    mtime: float
    hash: Optional[str] = None
    
    def __eq__(self, other) -> bool:
        if not isinstance(other, FileState):
            return False
        # 根据是否有hash来选择比较方式
        if self.hash is not None and other.hash is not None:
            return self.hash == other.hash
        else:
            return self.size == other.size and abs(self.mtime - other.mtime) < 1.0


@dataclass 
class LastCommitInfo:
    """最后提交信息"""
    branch: str
    timestamp: str
    mode: str
    commit_hash: Optional[str] = None


@dataclass
class ChangeSummary:
    """变更摘要"""
    added: int = 0
    modified: int = 0
    deleted: int = 0
    unchanged: int = 0
    
    @property
    def total_changes(self) -> int:
        return self.added + self.modified + self.deleted
    
    @property
    def has_changes(self) -> bool:
        return self.total_changes > 0
    
    def __str__(self) -> str:
        return f"添加 {self.added}, 修改 {self.modified}, 删除 {self.deleted}, 未变 {self.unchanged}"
    
    def to_commit_message_line(self) -> str:
        return f"Files: +{self.added} ~{self.modified} -{self.deleted} ={self.unchanged}"


class IncrementalStateManager:
    """增量备份状态管理器"""
    
    def __init__(self, config: IncrementalConfig):
        self.config = config
        self.state_dir = Path(config.state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        
        self.last_commit_file = self.state_dir / "last_commit.json"
        self.file_index_file = self.state_dir / "file_index.json"
        
        self._file_index: Dict[str, FileState] = {}
        self._last_commit: Optional[LastCommitInfo] = None
        
        self._load_state()
    
    def _load_state(self):
        """加载状态文件"""
        try:
            # 加载文件索引
            if self.file_index_file.exists():
                with open(self.file_index_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._file_index = {
                        path: FileState(**state_data) 
                        for path, state_data in data.items()
                    }
                logger.debug(f"Loaded file index with {len(self._file_index)} entries")
            
            # 加载最后提交信息
            if self.last_commit_file.exists():
                with open(self.last_commit_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._last_commit = LastCommitInfo(**data)
                logger.debug(f"Loaded last commit info: {self._last_commit}")
                
        except Exception as e:
            logger.warning(f"Failed to load incremental state: {e}")
            logger.info("Starting with fresh incremental state")
    
    def _save_state(self):
        """保存状态文件"""
        try:
            # 保存文件索引
            with open(self.file_index_file, 'w', encoding='utf-8') as f:
                json.dump({
                    path: asdict(state) 
                    for path, state in self._file_index.items()
                }, f, indent=2, ensure_ascii=False)
            
            # 保存最后提交信息
            if self._last_commit:
                with open(self.last_commit_file, 'w', encoding='utf-8') as f:
                    json.dump(asdict(self._last_commit), f, indent=2, ensure_ascii=False)
                    
            logger.debug("Saved incremental state")
            
        except Exception as e:
            logger.error(f"Failed to save incremental state: {e}")
    
    def _calculate_file_hash(self, file_path: Path) -> str:
        """计算文件hash"""
        hasher = hashlib.sha256()
        try:
            with open(file_path, 'rb') as f:
                # 分块读取以处理大文件
                while chunk := f.read(8192):
                    hasher.update(chunk)
            return hasher.hexdigest()
        except Exception as e:
            logger.warning(f"Failed to calculate hash for {file_path}: {e}")
            return ""
    
    def _create_file_state(self, file_info: FileInfo) -> FileState:
        """创建文件状态"""
        try:
            stat = file_info.path.stat()
            state = FileState(
                size=stat.st_size,
                mtime=stat.st_mtime
            )
            
            # 如果配置为hash模式，计算文件hash
            if self.config.mode == "hash":
                state.hash = self._calculate_file_hash(file_info.path)
                
            return state
        except OSError as e:
            logger.warning(f"Failed to get file stats for {file_info.path}: {e}")
            return FileState(size=0, mtime=0.0)
    
    def analyze_changes(self, current_files: List[FileInfo]) -> ChangeSummary:
        """分析文件变更"""
        logger.info(f"Analyzing changes in {self.config.mode} mode...")
        
        # 创建当前文件状态索引
        current_states = {}
        for file_info in current_files:
            rel_path = file_info.relative_path
            current_states[rel_path] = self._create_file_state(file_info)
        
        summary = ChangeSummary()
        
        # 获取所有相关文件路径
        all_paths = set(current_states.keys()) | set(self._file_index.keys())
        
        for rel_path in all_paths:
            old_state = self._file_index.get(rel_path)
            new_state = current_states.get(rel_path)
            
            if old_state is None and new_state is not None:
                # 新增文件
                summary.added += 1
                logger.debug(f"Added: {rel_path}")
                
            elif old_state is not None and new_state is None:
                # 删除文件
                summary.deleted += 1
                logger.debug(f"Deleted: {rel_path}")
                
            elif old_state is not None and new_state is not None:
                # 检查是否修改
                if old_state == new_state:
                    summary.unchanged += 1
                    logger.debug(f"Unchanged: {rel_path}")
                else:
                    summary.modified += 1
                    logger.debug(f"Modified: {rel_path}")
        
        logger.info(f"Change analysis completed: {summary}")
        return summary
    
    def update_file_index(self, current_files: List[FileInfo]):
        """更新文件索引"""
        logger.info("Updating file index...")
        
        # 重建文件索引
        new_index = {}
        for file_info in current_files:
            rel_path = file_info.relative_path
            new_index[rel_path] = self._create_file_state(file_info)
        
        self._file_index = new_index
        logger.info(f"Updated file index with {len(self._file_index)} files")
    
    def update_last_commit(self, branch: str, mode: str, commit_hash: Optional[str] = None):
        """更新最后提交信息"""
        timestamp = datetime.now().isoformat()
        self._last_commit = LastCommitInfo(
            branch=branch,
            timestamp=timestamp,
            mode=mode,
            commit_hash=commit_hash
        )
        logger.info(f"Updated last commit info: {self._last_commit}")
    
    def save_state(self):
        """保存当前状态"""
        self._save_state()
    
    def is_first_backup(self) -> bool:
        """检查是否为首次备份"""
        return len(self._file_index) == 0
    
    def get_last_commit_info(self) -> Optional[LastCommitInfo]:
        """获取最后提交信息"""
        return self._last_commit
    
    def should_skip_backup(self, summary: ChangeSummary) -> bool:
        """根据配置判断是否应该跳过备份"""
        if not self.config.only_on_change:
            return False
        
        if self.is_first_backup():
            return False
            
        return not summary.has_changes
    
    def format_commit_message(self, base_message: str, summary: ChangeSummary) -> str:
        """格式化提交消息，包含变更摘要"""
        if not self.config.summary:
            return base_message
        
        lines = [base_message, ""]
        
        if summary.has_changes:
            lines.append(summary.to_commit_message_line())
        else:
            lines.append("Files: No changes detected")
            
        lines.append(f"Mode: {self.config.mode}")
        lines.append("")
        lines.append("🤖 Generated with incremental backup")
        
        return "\n".join(lines)


def create_incremental_manager(config: IncrementalConfig) -> Optional[IncrementalStateManager]:
    """创建增量备份管理器"""
    if not config.enabled:
        return None
    
    return IncrementalStateManager(config)