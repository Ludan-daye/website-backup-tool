import os
import json
from pathlib import Path
from typing import Optional, Dict, List, Any
from datetime import datetime
import logging
from cryptography.fernet import Fernet
import base64
import hashlib

import requests
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class GitHubTokenInfo(BaseModel):
    """GitHub Token信息"""
    configured: bool = False
    last4: Optional[str] = None
    updated_at: Optional[str] = None
    scopes: List[str] = Field(default_factory=list)
    repo_access: bool = False
    user: Optional[str] = None


class GitHubTokenRequest(BaseModel):
    """GitHub Token请求"""
    token: str = Field(..., description="GitHub Personal Access Token")


class SecretManager:
    """密钥管理器 - 安全地存储和管理敏感信息"""
    
    def __init__(self, secrets_dir: str = "runs/secrets"):
        self.secrets_dir = Path(secrets_dir)
        self.secrets_dir.mkdir(parents=True, exist_ok=True)
        
        self.github_file = self.secrets_dir / "github.enc"
        self.key_file = self.secrets_dir / "key.key"
        
        # 初始化加密密钥
        self._ensure_encryption_key()
    
    def _ensure_encryption_key(self):
        """确保加密密钥存在"""
        if not self.key_file.exists():
            key = Fernet.generate_key()
            with open(self.key_file, 'wb') as f:
                f.write(key)
            os.chmod(self.key_file, 0o600)  # 仅所有者可读写
        
        with open(self.key_file, 'rb') as f:
            self.key = f.read()
        
        self.cipher = Fernet(self.key)
    
    def _encrypt_data(self, data: str) -> bytes:
        """加密数据"""
        return self.cipher.encrypt(data.encode('utf-8'))
    
    def _decrypt_data(self, encrypted_data: bytes) -> str:
        """解密数据"""
        return self.cipher.decrypt(encrypted_data).decode('utf-8')
    
    def _get_token_last4(self, token: str) -> str:
        """获取token后4位"""
        if len(token) < 4:
            return token
        return "***" + token[-4:]
    
    def save_github_token(self, token: str) -> bool:
        """保存GitHub token"""
        try:
            # 验证token格式
            if not token.startswith(('ghp_', 'github_pat_')):
                raise ValueError("Invalid GitHub token format")
            
            # 加密并保存
            encrypted_data = self._encrypt_data(token)
            with open(self.github_file, 'wb') as f:
                f.write(encrypted_data)
            
            os.chmod(self.github_file, 0o600)
            
            # 保存元数据
            metadata = {
                "last4": self._get_token_last4(token),
                "updated_at": datetime.utcnow().isoformat(),
                "configured": True
            }
            
            metadata_file = self.secrets_dir / "github_meta.json"
            with open(metadata_file, 'w') as f:
                json.dump(metadata, f, indent=2)
            
            logger.info("GitHub token saved successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to save GitHub token: {e}")
            return False
    
    def get_github_token(self) -> Optional[str]:
        """获取GitHub token"""
        try:
            if not self.github_file.exists():
                return None
            
            with open(self.github_file, 'rb') as f:
                encrypted_data = f.read()
            
            return self._decrypt_data(encrypted_data)
            
        except Exception as e:
            logger.error(f"Failed to retrieve GitHub token: {e}")
            return None
    
    def get_github_token_info(self) -> GitHubTokenInfo:
        """获取GitHub token状态信息（不包含明文）"""
        try:
            metadata_file = self.secrets_dir / "github_meta.json"
            
            if not metadata_file.exists() or not self.github_file.exists():
                return GitHubTokenInfo(configured=False)
            
            with open(metadata_file, 'r') as f:
                metadata = json.load(f)
            
            return GitHubTokenInfo(
                configured=True,
                last4=metadata.get("last4"),
                updated_at=metadata.get("updated_at"),
                scopes=metadata.get("scopes", []),
                repo_access=metadata.get("repo_access", False),
                user=metadata.get("user")
            )
            
        except Exception as e:
            logger.error(f"Failed to get GitHub token info: {e}")
            return GitHubTokenInfo(configured=False)
    
    def test_github_token(self, token: str) -> Dict[str, Any]:
        """测试GitHub token"""
        try:
            headers = {
                "Authorization": f"token {token}",
                "Accept": "application/vnd.github.v3+json",
                "User-Agent": "website-backup/1.0"
            }
            
            # 测试基本API访问
            response = requests.get(
                "https://api.github.com/user",
                headers=headers,
                timeout=10
            )
            
            if response.status_code == 200:
                user_data = response.json()
                
                # 获取token的权限范围
                scopes = response.headers.get("X-OAuth-Scopes", "").split(", ")
                scopes = [s.strip() for s in scopes if s.strip()]
                
                # 检查仓库访问权限
                repo_response = requests.get(
                    "https://api.github.com/user/repos",
                    headers=headers,
                    timeout=10
                )
                repo_access = repo_response.status_code == 200
                
                return {
                    "success": True,
                    "user": user_data.get("login"),
                    "scopes": scopes,
                    "repo_access": repo_access,
                    "message": f"Token valid for user: {user_data.get('login')}"
                }
            
            elif response.status_code == 401:
                return {
                    "success": False,
                    "error": "invalid_token",
                    "message": "Invalid or expired token"
                }
            
            elif response.status_code == 403:
                # 可能是权限不足或速率限制
                rate_limit = response.headers.get("X-RateLimit-Remaining", "0")
                if rate_limit == "0":
                    return {
                        "success": False,
                        "error": "rate_limit",
                        "message": "GitHub API rate limit exceeded"
                    }
                else:
                    return {
                        "success": False,
                        "error": "insufficient_permissions",
                        "message": "Token lacks required permissions"
                    }
            
            else:
                return {
                    "success": False,
                    "error": "api_error",
                    "message": f"GitHub API error: {response.status_code}"
                }
                
        except requests.exceptions.Timeout:
            return {
                "success": False,
                "error": "timeout",
                "message": "Request to GitHub API timed out"
            }
        
        except requests.exceptions.ConnectionError:
            return {
                "success": False,
                "error": "connection_error",
                "message": "Failed to connect to GitHub API"
            }
        
        except Exception as e:
            logger.error(f"Failed to test GitHub token: {e}")
            return {
                "success": False,
                "error": "unknown_error",
                "message": str(e)
            }
    
    def delete_github_token(self) -> bool:
        """删除GitHub token"""
        try:
            files_to_remove = [
                self.github_file,
                self.secrets_dir / "github_meta.json"
            ]
            
            for file_path in files_to_remove:
                if file_path.exists():
                    file_path.unlink()
            
            logger.info("GitHub token deleted successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete GitHub token: {e}")
            return False
    
    def rotate_github_token(self, new_token: str) -> bool:
        """轮换GitHub token"""
        # 测试新token
        test_result = self.test_github_token(new_token)
        if not test_result["success"]:
            return False
        
        # 保存新token
        return self.save_github_token(new_token)


# 全局密钥管理器实例
secret_manager = SecretManager()