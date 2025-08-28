from typing import List, Optional, Dict, Any
from pathlib import Path
import yaml
import os
from pydantic import BaseModel, Field, validator


class GitHubConfig(BaseModel):
    """GitHub repository configuration"""
    
    repo: str = Field(..., description="GitHub repository in format 'username/repo'")
    branch: str = Field(default="backup", description="Target branch for backup")
    token: str = Field(..., description="GitHub Personal Access Token")
    
    @validator('repo')
    def validate_repo_format(cls, v):
        if '/' not in v or v.count('/') != 1:
            raise ValueError('Repository must be in format "username/repo"')
        return v


class ScheduleConfig(BaseModel):
    """调度配置"""
    
    enabled: bool = Field(default=False, description="Enable scheduling")
    cron: Optional[str] = Field(default=None, description="Cron expression for scheduling")
    timezone: str = Field(default="UTC", description="Timezone for scheduling")
    run_on_start: bool = Field(default=False, description="Run immediately when daemon starts")
    misfire_grace_time: int = Field(default=60, description="Misfire grace time in seconds")
    max_instances: int = Field(default=1, description="Maximum concurrent instances")
    jitter_sec: int = Field(default=0, description="Random jitter in seconds to avoid clustering")
    misfire_policy: str = Field(default="skip", description="Misfire policy: skip or run_immediately")
    
    @validator('misfire_policy')
    def validate_misfire_policy(cls, v):
        if v not in ['skip', 'run_immediately']:
            raise ValueError('Misfire policy must be "skip" or "run_immediately"')
        return v


class IncrementalConfig(BaseModel):
    """增量备份配置"""
    
    enabled: bool = Field(default=True, description="Enable incremental backup")
    mode: str = Field(default="mtime_size", description="Detection mode: mtime_size or hash")
    only_on_change: bool = Field(default=True, description="Skip commit when no changes detected")
    summary: bool = Field(default=True, description="Include change summary in commit message")
    state_dir: str = Field(default="runs/state", description="Directory for storing incremental state")
    
    @validator('mode')
    def validate_mode(cls, v):
        if v not in ['mtime_size', 'hash']:
            raise ValueError('Incremental mode must be "mtime_size" or "hash"')
        return v


class BackupConfig(BaseModel):
    """Backup configuration"""
    
    # Source paths to backup
    paths: List[str] = Field(..., description="List of paths to backup")
    
    # File filtering
    include: List[str] = Field(default=["*"], description="File patterns to include")
    exclude: List[str] = Field(default=[], description="File patterns to exclude")
    
    # Backup mode and output
    mode: str = Field(default="archive", description="Backup mode: archive or tree")
    output_dir: str = Field(default="backups", description="Output directory for backups")
    archive_name_template: str = Field(default="backup_{timestamp}", description="Archive naming template")
    
    # File system options
    follow_symlinks: bool = Field(default=False, description="Follow symbolic links")
    include_hidden: bool = Field(default=True, description="Include hidden files")
    cross_filesystem: bool = Field(default=False, description="Cross filesystem boundaries")
    
    # Incremental backup configuration
    incremental: IncrementalConfig = Field(default_factory=IncrementalConfig)
    
    # Scheduling (deprecated, moved to schedule section)
    cron: Optional[str] = Field(default=None, description="Cron expression for scheduling (deprecated)")
    
    # Legacy options (for backward compatibility)
    compress: bool = Field(default=True, description="Compress backup files (legacy, use mode)")
    
    @validator('mode')
    def validate_mode(cls, v):
        if v not in ['archive', 'tree']:
            raise ValueError('Backup mode must be "archive" or "tree"')
        return v


class DatabaseItemConfig(BaseModel):
    """Single database backup configuration"""
    
    name: str = Field(..., description="Database backup name (identifier)")
    engine: str = Field(..., description="Database engine: mysql, postgres, sqlite")
    
    # Connection details
    host: Optional[str] = Field(default=None, description="Database host")
    port: Optional[int] = Field(default=None, description="Database port") 
    user: Optional[str] = Field(default=None, description="Database username")
    password_env: Optional[str] = Field(default=None, description="Environment variable containing password")
    database: Optional[str] = Field(default=None, description="Database name")
    
    # SQLite specific
    path: Optional[str] = Field(default=None, description="SQLite database file path")
    
    # Dump options
    options: Dict[str, Any] = Field(default_factory=dict, description="Engine-specific options")
    compress: bool = Field(default=True, description="Compress dump with gzip")
    timeout_sec: int = Field(default=300, description="Timeout in seconds")
    ignore_tables: List[str] = Field(default_factory=list, description="Tables to ignore in dump")
    
    @validator('engine')
    def validate_engine(cls, v):
        if v not in ['mysql', 'postgres', 'sqlite']:
            raise ValueError('Database engine must be one of: mysql, postgres, sqlite')
        return v
    
    @validator('timeout_sec')
    def validate_timeout(cls, v):
        if not 10 <= v <= 3600:
            raise ValueError('Timeout must be between 10 and 3600 seconds')
        return v
    
    def validate_config(self) -> List[str]:
        """Validate configuration and return list of validation errors"""
        errors = []
        
        if self.engine == 'sqlite':
            if not self.path:
                errors.append(f"SQLite database '{self.name}' missing required 'path' field")
            elif not Path(self.path).exists():
                errors.append(f"SQLite database file does not exist: {self.path}")
        else:
            # MySQL/PostgreSQL validation
            if not self.host:
                errors.append(f"Database '{self.name}' missing required 'host' field")
            if not self.user:
                errors.append(f"Database '{self.name}' missing required 'user' field")
            if not self.database:
                errors.append(f"Database '{self.name}' missing required 'database' field")
            if not self.password_env:
                errors.append(f"Database '{self.name}' missing required 'password_env' field")
            elif not os.getenv(self.password_env):
                errors.append(f"Environment variable '{self.password_env}' not set or empty")
        
        return errors


class DatabaseConfig(BaseModel):
    """Database backup configuration"""
    
    enabled: bool = Field(default=False, description="Enable database backup")
    items: List[DatabaseItemConfig] = Field(default_factory=list, description="List of databases to backup")
    
    # Legacy fields for backward compatibility
    type: Optional[str] = Field(default=None, description="Database type (legacy)")
    host: Optional[str] = Field(default=None, description="Database host (legacy)")
    port: Optional[int] = Field(default=None, description="Database port (legacy)")
    username: Optional[str] = Field(default=None, description="Database username (legacy)")
    password: Optional[str] = Field(default=None, description="Database password (legacy)")
    database: Optional[str] = Field(default=None, description="Database name (legacy)")
    
    def __init__(self, **data):
        # Convert legacy format to new format
        if data.get('enabled') and data.get('type') and not data.get('items'):
            legacy_item = DatabaseItemConfig(
                name=data.get('database', 'default'),
                engine=data.get('type'),
                host=data.get('host'),
                port=data.get('port'),
                user=data.get('username'),
                database=data.get('database'),
                password_env=f"{data.get('type', 'db').upper()}_PASSWORD"
            )
            data['items'] = [legacy_item.dict()]
        
        super().__init__(**data)
    
    def validate_all_items(self) -> Dict[str, List[str]]:
        """Validate all database items and return errors grouped by database name"""
        all_errors = {}
        
        if not self.enabled:
            return all_errors
            
        if not self.items:
            all_errors['general'] = ['Database backup enabled but no database items configured']
            return all_errors
            
        # Check for duplicate names
        names = [item.name for item in self.items]
        duplicates = [name for name in set(names) if names.count(name) > 1]
        if duplicates:
            all_errors['general'] = [f'Duplicate database names: {", ".join(duplicates)}']
        
        # Validate each item
        for item in self.items:
            errors = item.validate_config()
            if errors:
                all_errors[item.name] = errors
                
        return all_errors


class AppConfig(BaseModel):
    """Main application configuration"""
    
    github: GitHubConfig
    backup: BackupConfig
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    schedule: ScheduleConfig = Field(default_factory=ScheduleConfig)
    
    # Logging
    log_level: str = Field(default="INFO", description="Log level")
    log_file: Optional[str] = Field(default=None, description="Log file path")
    
    @classmethod
    def from_yaml(cls, config_path: Path) -> 'AppConfig':
        """Load configuration from YAML file"""
        if not config_path.exists():
            raise FileNotFoundError(f"Configuration file not found: {config_path}")
        
        with open(config_path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)
        
        return cls(**data)
    
    def validate_paths(self) -> List[str]:
        """Validate and return existing backup paths"""
        valid_paths = []
        invalid_paths = []
        
        for path_str in self.backup.paths:
            path = Path(path_str)
            if path.exists():
                valid_paths.append(str(path.resolve()))
            else:
                invalid_paths.append(path_str)
        
        if invalid_paths:
            raise ValueError(f"Invalid paths found: {', '.join(invalid_paths)}")
        
        return valid_paths