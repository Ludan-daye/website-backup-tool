"""
数据库备份模块
支持 MySQL、PostgreSQL、SQLite 数据库导出
"""
import os
import subprocess
import shutil
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class DatabaseBackup:
    """数据库备份处理器"""
    
    def __init__(self, db_config: Dict[str, Any], output_dir: Path):
        self.config = db_config
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
    def backup_all(self) -> List[Path]:
        """执行数据库备份，返回生成的文件路径列表"""
        if not self.config.get('enabled', False):
            logger.info("Database backup is disabled")
            return []
            
        db_type = self.config.get('type', '').lower()
        logger.info(f"Starting database backup: {db_type}")
        
        try:
            if db_type == 'mysql':
                return self._backup_mysql()
            elif db_type == 'postgresql':
                return self._backup_postgresql()
            elif db_type == 'sqlite':
                return self._backup_sqlite()
            else:
                logger.error(f"Unsupported database type: {db_type}")
                return []
                
        except Exception as e:
            logger.error(f"Database backup failed: {e}")
            return []
    
    def _backup_mysql(self) -> List[Path]:
        """MySQL 数据库备份"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = self.output_dir / f"mysql_{self.config['database']}_{timestamp}.sql"
        
        # 构建 mysqldump 命令
        cmd = [
            'mysqldump',
            '--single-transaction',
            '--routines',
            '--triggers',
            '--no-tablespaces',
            '--set-gtid-purged=OFF',
            f"--host={self.config.get('host', 'localhost')}",
            f"--port={self.config.get('port', 3306)}",
            f"--user={self.config['username']}",
        ]
        
        # 处理密码（通过环境变量或命令行）
        password = self.config.get('password')
        env = os.environ.copy()
        if password:
            env['MYSQL_PWD'] = password
            
        cmd.append(self.config['database'])
        
        logger.info(f"Running mysqldump to {output_file}")
        
        with open(output_file, 'w') as f:
            result = subprocess.run(
                cmd,
                stdout=f,
                stderr=subprocess.PIPE,
                env=env,
                text=True,
                timeout=1800  # 30分钟超时
            )
            
        if result.returncode != 0:
            error_msg = result.stderr.decode() if result.stderr else "Unknown error"
            logger.error(f"mysqldump failed: {error_msg}")
            if output_file.exists():
                output_file.unlink()
            return []
            
        logger.info(f"MySQL backup completed: {output_file} ({output_file.stat().st_size} bytes)")
        return [output_file]
    
    def _backup_postgresql(self) -> List[Path]:
        """PostgreSQL 数据库备份"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = self.output_dir / f"postgresql_{self.config['database']}_{timestamp}.sql"
        
        # 构建 pg_dump 命令
        cmd = [
            'pg_dump',
            '--verbose',
            '--clean',
            '--no-password',
            '--format=custom',
            f"--host={self.config.get('host', 'localhost')}",
            f"--port={self.config.get('port', 5432)}",
            f"--username={self.config['username']}",
            f"--dbname={self.config['database']}"
        ]
        
        # PostgreSQL 使用环境变量传递密码
        env = os.environ.copy()
        if self.config.get('password'):
            env['PGPASSWORD'] = self.config['password']
            
        logger.info(f"Running pg_dump to {output_file}")
        
        with open(output_file, 'wb') as f:
            result = subprocess.run(
                cmd,
                stdout=f,
                stderr=subprocess.PIPE,
                env=env,
                timeout=1800  # 30分钟超时
            )
            
        if result.returncode != 0:
            error_msg = result.stderr.decode() if result.stderr else "Unknown error"
            logger.error(f"pg_dump failed: {error_msg}")
            if output_file.exists():
                output_file.unlink()
            return []
            
        logger.info(f"PostgreSQL backup completed: {output_file} ({output_file.stat().st_size} bytes)")
        return [output_file]
    
    def _backup_sqlite(self) -> List[Path]:
        """SQLite 数据库备份"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        db_path = Path(self.config['database'])  # SQLite中database字段是文件路径
        
        if not db_path.exists():
            logger.error(f"SQLite database file not found: {db_path}")
            return []
            
        # SQLite 备份：直接复制文件
        output_file = self.output_dir / f"sqlite_{db_path.stem}_{timestamp}.db"
        
        try:
            logger.info(f"Copying SQLite database: {db_path} -> {output_file}")
            shutil.copy2(db_path, output_file)
            
            # 同时创建 SQL dump（可选，便于查看）
            sql_output = self.output_dir / f"sqlite_{db_path.stem}_{timestamp}.sql"
            cmd = ['sqlite3', str(db_path), '.dump']
            
            with open(sql_output, 'w') as f:
                result = subprocess.run(
                    cmd,
                    stdout=f,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=300  # 5分钟超时
                )
                
            backup_files = [output_file]
            if result.returncode == 0:
                logger.info(f"SQLite SQL dump created: {sql_output}")
                backup_files.append(sql_output)
            else:
                logger.warning(f"SQLite dump failed, but binary copy succeeded")
                
            logger.info(f"SQLite backup completed: {len(backup_files)} files")
            return backup_files
            
        except Exception as e:
            logger.error(f"SQLite backup failed: {e}")
            return []
    
    def test_connection(self) -> Dict[str, Any]:
        """测试数据库连接"""
        if not self.config.get('enabled', False):
            return {"success": False, "message": "Database backup is disabled"}
            
        db_type = self.config.get('type', '').lower()
        
        try:
            if db_type == 'mysql':
                return self._test_mysql_connection()
            elif db_type == 'postgresql':
                return self._test_postgresql_connection()
            elif db_type == 'sqlite':
                return self._test_sqlite_connection()
            else:
                return {"success": False, "message": f"Unsupported database type: {db_type}"}
                
        except Exception as e:
            return {"success": False, "message": str(e)}
    
    def _test_mysql_connection(self) -> Dict[str, Any]:
        """测试MySQL连接"""
        cmd = [
            'mysql',
            f"--host={self.config.get('host', 'localhost')}",
            f"--port={self.config.get('port', 3306)}",
            f"--user={self.config['username']}",
            '--execute=SELECT VERSION();'
        ]
        
        env = os.environ.copy()
        if self.config.get('password'):
            env['MYSQL_PWD'] = self.config['password']
            
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            env=env,
            timeout=10
        )
        
        if result.returncode == 0:
            version = result.stdout.strip().split('\n')[-1]
            return {"success": True, "message": f"MySQL connection OK", "version": version}
        else:
            return {"success": False, "message": result.stderr.strip()}
    
    def _test_postgresql_connection(self) -> Dict[str, Any]:
        """测试PostgreSQL连接"""
        cmd = [
            'psql',
            f"--host={self.config.get('host', 'localhost')}",
            f"--port={self.config.get('port', 5432)}",
            f"--username={self.config['username']}",
            f"--dbname={self.config['database']}",
            '--command=SELECT version();'
        ]
        
        env = os.environ.copy()
        if self.config.get('password'):
            env['PGPASSWORD'] = self.config['password']
            
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            env=env,
            timeout=10
        )
        
        if result.returncode == 0:
            version_line = [line for line in result.stdout.split('\n') if 'PostgreSQL' in line]
            version = version_line[0].strip() if version_line else "Unknown"
            return {"success": True, "message": "PostgreSQL connection OK", "version": version}
        else:
            return {"success": False, "message": result.stderr.strip()}
    
    def _test_sqlite_connection(self) -> Dict[str, Any]:
        """测试SQLite连接"""
        db_path = Path(self.config['database'])
        
        if not db_path.exists():
            return {"success": False, "message": f"SQLite database file not found: {db_path}"}
            
        try:
            cmd = ['sqlite3', str(db_path), 'SELECT sqlite_version();']
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode == 0:
                version = result.stdout.strip()
                return {"success": True, "message": "SQLite connection OK", "version": f"SQLite {version}"}
            else:
                return {"success": False, "message": result.stderr.strip()}
                
        except Exception as e:
            return {"success": False, "message": str(e)}