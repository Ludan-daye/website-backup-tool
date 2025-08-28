import os
import shutil
import tempfile
from pathlib import Path
from typing import Optional, Tuple, List
from dataclasses import dataclass
import logging
import requests
from git import Repo, InvalidGitRepositoryError, GitCommandError
from git.remote import PushInfo

logger = logging.getLogger(__name__)


@dataclass
class GitHubResult:
    """GitHub操作结果"""
    success: bool
    message: str
    commit_hash: Optional[str] = None
    pushed_files: List[str] = None
    
    def __post_init__(self):
        if self.pushed_files is None:
            self.pushed_files = []


class GitHubClient:
    """GitHub客户端，负责仓库操作"""
    
    def __init__(self, repo_name: str, branch: str, token: str):
        self.repo_name = repo_name  # format: "username/repo"
        self.branch = branch
        self.token = token
        self.repo_url = f"https://{token}@github.com/{repo_name}.git"
        self.api_url = f"https://api.github.com/repos/{repo_name}"
        self.local_repo_path: Optional[Path] = None
        self.repo: Optional[Repo] = None
    
    def validate_credentials(self) -> GitHubResult:
        """验证GitHub凭证和仓库访问权限"""
        try:
            headers = {
                'Authorization': f'token {self.token}',
                'Accept': 'application/vnd.github.v3+json'
            }
            
            # 检查仓库是否存在和可访问
            response = requests.get(self.api_url, headers=headers, timeout=10)
            
            if response.status_code == 404:
                return GitHubResult(
                    success=False,
                    message=f"Repository '{self.repo_name}' not found or not accessible"
                )
            elif response.status_code == 401:
                return GitHubResult(
                    success=False,
                    message="Invalid GitHub token or insufficient permissions"
                )
            elif response.status_code != 200:
                return GitHubResult(
                    success=False,
                    message=f"GitHub API error: {response.status_code} - {response.text}"
                )
            
            repo_info = response.json()
            logger.info(f"Repository validated: {repo_info.get('full_name')}")
            
            return GitHubResult(
                success=True,
                message=f"Repository '{self.repo_name}' is accessible"
            )
            
        except requests.RequestException as e:
            return GitHubResult(
                success=False,
                message=f"Network error while validating repository: {e}"
            )
        except Exception as e:
            return GitHubResult(
                success=False,
                message=f"Unexpected error during validation: {e}"
            )
    
    def setup_local_repo(self, workspace_dir: Path) -> GitHubResult:
        """设置本地仓库"""
        try:
            self.local_repo_path = workspace_dir / f".backup_repo_{self.repo_name.replace('/', '_')}"
            
            if self.local_repo_path.exists():
                # 尝试打开已存在的仓库
                try:
                    self.repo = Repo(self.local_repo_path)
                    logger.info(f"Using existing repository at: {self.local_repo_path}")
                    
                    # 更新远程仓库
                    return self._update_existing_repo()
                    
                except InvalidGitRepositoryError:
                    # 如果目录存在但不是有效的git仓库，删除重新克隆
                    logger.warning(f"Invalid git repository found, removing: {self.local_repo_path}")
                    shutil.rmtree(self.local_repo_path)
                    return self._clone_repository()
            else:
                # 克隆新仓库
                return self._clone_repository()
                
        except Exception as e:
            return GitHubResult(
                success=False,
                message=f"Failed to setup local repository: {e}"
            )
    
    def _clone_repository(self) -> GitHubResult:
        """克隆仓库"""
        try:
            logger.info(f"Cloning repository {self.repo_name} to {self.local_repo_path}")
            
            # 创建父目录
            self.local_repo_path.parent.mkdir(parents=True, exist_ok=True)
            
            # 克隆仓库
            self.repo = Repo.clone_from(
                self.repo_url,
                self.local_repo_path,
                branch=self.branch if self._branch_exists() else None
            )
            
            # 如果目标分支不存在，创建它
            if self.branch not in [ref.name.split('/')[-1] for ref in self.repo.refs]:
                self._create_branch()
            
            return GitHubResult(
                success=True,
                message=f"Repository cloned successfully to {self.local_repo_path}"
            )
            
        except GitCommandError as e:
            return GitHubResult(
                success=False,
                message=f"Git clone failed: {e}"
            )
        except Exception as e:
            return GitHubResult(
                success=False,
                message=f"Unexpected error during clone: {e}"
            )
    
    def _update_existing_repo(self) -> GitHubResult:
        """更新已存在的仓库"""
        try:
            # 检查并切换到目标分支
            current_branch = self.repo.active_branch.name
            if current_branch != self.branch:
                # 切换或创建分支
                try:
                    self.repo.git.checkout(self.branch)
                except GitCommandError:
                    # 分支不存在，创建新分支
                    self.repo.git.checkout('-b', self.branch)
            
            # 拉取最新更改
            logger.info(f"Pulling latest changes from {self.branch}")
            origin = self.repo.remotes.origin
            origin.pull()
            
            return GitHubResult(
                success=True,
                message=f"Repository updated successfully"
            )
            
        except GitCommandError as e:
            # 如果pull失败，可能是因为远程分支不存在
            logger.warning(f"Pull failed: {e}")
            return GitHubResult(
                success=True,
                message=f"Repository ready (pull failed, but continuing)"
            )
        except Exception as e:
            return GitHubResult(
                success=False,
                message=f"Failed to update repository: {e}"
            )
    
    def _branch_exists(self) -> bool:
        """检查远程分支是否存在"""
        try:
            headers = {
                'Authorization': f'token {self.token}',
                'Accept': 'application/vnd.github.v3+json'
            }
            url = f"{self.api_url}/branches/{self.branch}"
            response = requests.get(url, headers=headers, timeout=10)
            return response.status_code == 200
        except:
            return False
    
    def _create_branch(self) -> None:
        """创建新分支"""
        try:
            # 创建并切换到新分支
            self.repo.git.checkout('-b', self.branch)
            logger.info(f"Created new branch: {self.branch}")
        except GitCommandError as e:
            logger.warning(f"Failed to create branch {self.branch}: {e}")
    
    def push_backup(self, backup_path: Path, commit_message: str) -> GitHubResult:
        """推送备份到GitHub"""
        if not self.repo or not self.local_repo_path:
            return GitHubResult(
                success=False,
                message="Repository not initialized. Call setup_local_repo first."
            )
        
        try:
            # 清理仓库目录（保留.git）
            self._clean_repo_directory()
            
            # 复制备份文件到仓库目录
            pushed_files = self._copy_backup_to_repo(backup_path)
            
            # 检查是否有变更
            if not self._has_changes():
                return GitHubResult(
                    success=True,
                    message="No changes to commit",
                    pushed_files=pushed_files
                )
            
            # 提交更改
            commit_result = self._commit_changes(commit_message)
            if not commit_result.success:
                return commit_result
            
            # 推送到远程
            push_result = self._push_to_remote()
            if not push_result.success:
                return push_result
            
            return GitHubResult(
                success=True,
                message=f"Backup pushed successfully to {self.repo_name}:{self.branch}",
                commit_hash=commit_result.commit_hash,
                pushed_files=pushed_files
            )
            
        except Exception as e:
            return GitHubResult(
                success=False,
                message=f"Failed to push backup: {e}"
            )
    
    def _clean_repo_directory(self) -> None:
        """清理仓库目录，保留.git"""
        for item in self.local_repo_path.iterdir():
            if item.name != '.git':
                if item.is_dir():
                    shutil.rmtree(item)
                else:
                    item.unlink()
    
    def _copy_backup_to_repo(self, backup_path: Path) -> List[str]:
        """复制备份文件到仓库目录"""
        pushed_files = []
        
        if backup_path.is_file():
            # 如果是压缩包文件，直接复制
            dest_path = self.local_repo_path / backup_path.name
            shutil.copy2(backup_path, dest_path)
            pushed_files.append(backup_path.name)
            logger.info(f"Copied archive file: {backup_path.name}")
            
        elif backup_path.is_dir():
            # 如果是目录，复制整个目录结构
            for item in backup_path.rglob('*'):
                if item.is_file():
                    relative_path = item.relative_to(backup_path)
                    dest_path = self.local_repo_path / relative_path
                    dest_path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(item, dest_path)
                    pushed_files.append(str(relative_path))
            
            logger.info(f"Copied directory structure: {len(pushed_files)} files")
        
        return pushed_files
    
    def _has_changes(self) -> bool:
        """检查是否有需要提交的更改"""
        try:
            # 检查未跟踪的文件
            untracked = self.repo.untracked_files
            # 检查已修改的文件
            modified = [item.a_path for item in self.repo.index.diff(None)]
            # 检查staged的文件
            staged = [item.a_path for item in self.repo.index.diff("HEAD")]
            
            return len(untracked) > 0 or len(modified) > 0 or len(staged) > 0
        except:
            return True  # 如果检查失败，假设有更改
    
    def _commit_changes(self, message: str) -> GitHubResult:
        """提交更改"""
        try:
            # 添加所有文件
            self.repo.git.add('.')
            
            # 提交
            commit = self.repo.index.commit(message)
            
            logger.info(f"Committed changes: {commit.hexsha[:8]}")
            return GitHubResult(
                success=True,
                message="Changes committed successfully",
                commit_hash=commit.hexsha
            )
            
        except GitCommandError as e:
            return GitHubResult(
                success=False,
                message=f"Failed to commit changes: {e}"
            )
    
    def _push_to_remote(self) -> GitHubResult:
        """推送到远程仓库"""
        try:
            origin = self.repo.remotes.origin
            push_info = origin.push(self.branch)
            
            # 检查推送结果
            for info in push_info:
                if info.flags & PushInfo.ERROR:
                    return GitHubResult(
                        success=False,
                        message=f"Push failed: {info.summary}"
                    )
            
            logger.info(f"Pushed to {self.repo_name}:{self.branch}")
            return GitHubResult(
                success=True,
                message="Pushed to remote successfully"
            )
            
        except GitCommandError as e:
            return GitHubResult(
                success=False,
                message=f"Failed to push to remote: {e}"
            )
    
    def get_repo_info(self) -> dict:
        """获取仓库信息"""
        return {
            'repo_name': self.repo_name,
            'branch': self.branch,
            'local_path': str(self.local_repo_path) if self.local_repo_path else None,
            'repo_url': f"https://github.com/{self.repo_name}",
            'branch_url': f"https://github.com/{self.repo_name}/tree/{self.branch}"
        }
    
    def cleanup(self) -> None:
        """清理临时文件"""
        if self.local_repo_path and self.local_repo_path.exists():
            try:
                shutil.rmtree(self.local_repo_path)
                logger.info(f"Cleaned up local repository: {self.local_repo_path}")
            except Exception as e:
                logger.warning(f"Failed to cleanup local repository: {e}")