"""
Enhanced Database Backup Module

Supports MySQL, PostgreSQL, and SQLite with secure credential handling,
compression, timeout management, and proper cleanup.
"""
import os
import subprocess
import tempfile
import gzip
import shutil
import signal
import time
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime
from contextlib import contextmanager

logger = logging.getLogger(__name__)


@dataclass
class DatabaseDumpResult:
    """Result of a database dump operation"""
    name: str
    engine: str
    status: str  # success, failed, skipped
    size_bytes: int = 0
    path: Optional[str] = None
    took_ms: int = 0
    message: str = ""
    error: Optional[str] = None
    
    @property
    def size_mb(self) -> float:
        return round(self.size_bytes / 1024 / 1024, 2)


class DatabaseDumpExecutor:
    """Handles database dump operations with security and reliability"""
    
    def __init__(self, temp_dir: Path, output_dir: Path, run_id: str):
        self.temp_dir = temp_dir
        self.output_dir = output_dir
        self.run_id = run_id
        self.processes: List[subprocess.Popen] = []  # Track for cleanup
        
        # Create directories
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Set secure permissions on temp directory
        os.chmod(self.temp_dir, 0o700)
    
    @contextmanager
    def secure_temp_file(self, suffix: str = '.sql'):
        """Create a temporary file with secure permissions"""
        fd, path = tempfile.mkstemp(suffix=suffix, dir=self.temp_dir)
        try:
            # Set secure permissions (owner read/write only)
            os.chmod(path, 0o600)
            with os.fdopen(fd, 'wb') as f:
                yield f, path
        finally:
            # Clean up if file still exists
            if os.path.exists(path):
                try:
                    os.unlink(path)
                except OSError:
                    logger.warning(f"Failed to clean up temp file: {path}")
    
    def check_tool_availability(self) -> Dict[str, bool]:
        """Check if required database tools are available"""
        tools = {
            'mysql': 'mysqldump',
            'postgres': 'pg_dump',
            'sqlite': 'sqlite3'
        }
        
        availability = {}
        for engine, tool in tools.items():
            try:
                result = subprocess.run([tool, '--version'], 
                                      capture_output=True, timeout=5)
                availability[engine] = result.returncode == 0
                if result.returncode == 0:
                    logger.debug(f"{tool} available: {result.stdout.decode().split()[0]}")
            except (subprocess.TimeoutExpired, FileNotFoundError):
                availability[engine] = False
                logger.debug(f"{tool} not available")
        
        return availability
    
    def validate_database_config(self, db_config) -> List[str]:
        """Validate database configuration and check tool availability"""
        errors = []
        
        # Check basic config validation
        config_errors = db_config.validate_all_items()
        for db_name, db_errors in config_errors.items():
            errors.extend([f"{db_name}: {err}" for err in db_errors])
        
        # Check tool availability
        if db_config.enabled and db_config.items:
            availability = self.check_tool_availability()
            for item in db_config.items:
                if not availability.get(item.engine, False):
                    tool_name = {'mysql': 'mysqldump', 'postgres': 'pg_dump', 'sqlite': 'sqlite3'}[item.engine]
                    errors.append(f"{item.name}: Required tool '{tool_name}' not found in PATH")
        
        return errors
    
    def dump_mysql_database(self, item) -> DatabaseDumpResult:
        """Dump MySQL database using mysqldump"""
        start_time = time.time()
        
        # Prepare command
        cmd = ['mysqldump']
        
        # Connection parameters
        if item.host:
            cmd.extend(['-h', item.host])
        if item.port:
            cmd.extend(['-P', str(item.port)])
        if item.user:
            cmd.extend(['-u', item.user])
        
        # Dump options
        cmd.extend([
            '--single-transaction',  # Consistent snapshot
            '--hex-blob',           # Binary data safety
            '--routines',           # Include stored procedures
            '--triggers',           # Include triggers
            '--no-create-db',       # Don't include CREATE DATABASE
        ])
        
        # Handle ignored tables
        for table in item.ignore_tables:
            cmd.extend(['--ignore-table', f"{item.database}.{table}"])
        
        # Add custom options
        for option, value in item.options.items():
            if value is True:
                cmd.append(f'--{option}')
            elif value is not False:
                cmd.extend([f'--{option}', str(value)])
        
        # Add database name
        cmd.append(item.database)
        
        # Setup environment with password
        env = os.environ.copy()
        if item.password_env and os.getenv(item.password_env):
            env['MYSQL_PWD'] = os.getenv(item.password_env)
        
        return self._execute_dump_command(item, cmd, env, start_time)
    
    def dump_postgres_database(self, item) -> DatabaseDumpResult:
        """Dump PostgreSQL database using pg_dump"""
        start_time = time.time()
        
        # Prepare command
        cmd = ['pg_dump']
        
        # Connection parameters
        if item.host:
            cmd.extend(['-h', item.host])
        if item.port:
            cmd.extend(['-p', str(item.port)])
        if item.user:
            cmd.extend(['-U', item.user])
        
        # Dump options
        cmd.extend([
            '--verbose',            # Verbose output to stderr
            '--no-password',        # Don't prompt for password
            '--format=plain',       # Plain SQL format
            '--no-owner',           # Don't output owner commands
            '--no-privileges',      # Don't output privilege commands
        ])
        
        # Handle ignored tables
        for table in item.ignore_tables:
            cmd.extend(['--exclude-table', table])
        
        # Add custom options
        for option, value in item.options.items():
            if value is True:
                cmd.append(f'--{option}')
            elif value is not False:
                cmd.extend([f'--{option}', str(value)])
        
        # Add database name
        cmd.append(item.database)
        
        # Setup environment with password
        env = os.environ.copy()
        if item.password_env and os.getenv(item.password_env):
            env['PGPASSWORD'] = os.getenv(item.password_env)
        
        return self._execute_dump_command(item, cmd, env, start_time)
    
    def dump_sqlite_database(self, item) -> DatabaseDumpResult:
        """Dump SQLite database using .backup or file copy"""
        start_time = time.time()
        
        if not item.path or not Path(item.path).exists():
            return DatabaseDumpResult(
                name=item.name,
                engine='sqlite',
                status='failed',
                took_ms=int((time.time() - start_time) * 1000),
                message=f"SQLite file not found: {item.path}",
                error="File not found"
            )
        
        # Try using sqlite3 .backup command first
        try:
            timestamp = datetime.now().strftime('%Y%m%d-%H%M%S')
            output_filename = f"{Path(item.path).stem}_{timestamp}.db"
            
            with self.secure_temp_file(suffix='.db') as (temp_file, temp_path):
                temp_file.close()  # Close file handle for sqlite3
                
                # Use .backup command for consistent snapshot
                cmd = ['sqlite3', item.path, f'.backup {temp_path}']
                
                env = os.environ.copy()
                result = subprocess.run(
                    cmd,
                    env=env,
                    capture_output=True,
                    timeout=item.timeout_sec,
                    text=True
                )
                
                if result.returncode != 0:
                    raise subprocess.CalledProcessError(result.returncode, cmd, result.stderr)
                
                # Get file size before compression/moving
                file_size = os.path.getsize(temp_path)
                
                # Determine final path
                final_path = self._get_final_dump_path(item, output_filename)
                
                if item.compress:
                    # Compress the backup
                    with open(temp_path, 'rb') as src, gzip.open(f"{final_path}.gz", 'wb') as dst:
                        shutil.copyfileobj(src, dst)
                    final_path = f"{final_path}.gz"
                    final_size = os.path.getsize(final_path)
                else:
                    shutil.move(temp_path, final_path)
                    final_size = file_size
                
                # Set secure permissions on final file
                os.chmod(final_path, 0o600)
                
                took_ms = int((time.time() - start_time) * 1000)
                
                return DatabaseDumpResult(
                    name=item.name,
                    engine='sqlite',
                    status='success',
                    size_bytes=final_size,
                    path=str(final_path),
                    took_ms=took_ms,
                    message=f"SQLite backup completed ({file_size} -> {final_size} bytes)"
                )
                
        except Exception as e:
            logger.warning(f"SQLite .backup failed for {item.name}, trying file copy: {e}")
            
            # Fallback to file copy
            try:
                timestamp = datetime.now().strftime('%Y%m%d-%H%M%S')
                output_filename = f"{Path(item.path).stem}_{timestamp}.db"
                final_path = self._get_final_dump_path(item, output_filename)
                
                if item.compress:
                    with open(item.path, 'rb') as src, gzip.open(f"{final_path}.gz", 'wb') as dst:
                        shutil.copyfileobj(src, dst)
                    final_path = f"{final_path}.gz"
                
                else:
                    shutil.copy2(item.path, final_path)
                
                # Set secure permissions
                os.chmod(final_path, 0o600)
                final_size = os.path.getsize(final_path)
                took_ms = int((time.time() - start_time) * 1000)
                
                return DatabaseDumpResult(
                    name=item.name,
                    engine='sqlite',
                    status='success',
                    size_bytes=final_size,
                    path=str(final_path),
                    took_ms=took_ms,
                    message=f"SQLite file copy completed"
                )
                
            except Exception as copy_error:
                took_ms = int((time.time() - start_time) * 1000)
                return DatabaseDumpResult(
                    name=item.name,
                    engine='sqlite',
                    status='failed',
                    took_ms=took_ms,
                    message=f"SQLite backup failed: {copy_error}",
                    error=str(copy_error)
                )
    
    def _execute_dump_command(self, item, cmd: List[str], env: dict, start_time: float) -> DatabaseDumpResult:
        """Execute a database dump command with proper error handling and cleanup"""
        try:
            # Create output filename
            timestamp = datetime.now().strftime('%Y%m%d-%H%M%S')
            output_filename = f"{item.database}_{timestamp}.sql"
            
            with self.secure_temp_file() as (temp_file, temp_path):
                # Log command without sensitive information
                safe_cmd = [arg for arg in cmd if not any(env_var in arg for env_var in ['MYSQL_PWD', 'PGPASSWORD'])]
                logger.info(f"Executing dump for {item.name}: {item.user}@{item.host}:{item.port}/{item.database}")
                logger.debug(f"Dump command: {' '.join(safe_cmd)}")
                
                # Execute dump
                process = subprocess.Popen(
                    cmd,
                    stdout=temp_file,
                    stderr=subprocess.PIPE,
                    env=env,
                    text=True
                )
                self.processes.append(process)
                
                try:
                    _, stderr = process.communicate(timeout=item.timeout_sec)
                    
                    if process.returncode != 0:
                        raise subprocess.CalledProcessError(process.returncode, cmd, stderr)
                    
                    # Get dump size
                    temp_file.flush()
                    dump_size = os.path.getsize(temp_path)
                    
                    if dump_size == 0:
                        raise ValueError("Generated dump file is empty")
                    
                    # Move to final location
                    final_path = self._get_final_dump_path(item, output_filename)
                    
                    if item.compress:
                        # Compress the dump
                        with open(temp_path, 'rb') as src, gzip.open(f"{final_path}.gz", 'wb') as dst:
                            shutil.copyfileobj(src, dst)
                        final_path = f"{final_path}.gz"
                        final_size = os.path.getsize(final_path)
                    else:
                        shutil.move(temp_path, final_path)
                        final_size = dump_size
                    
                    # Set secure permissions
                    os.chmod(final_path, 0o600)
                    
                    took_ms = int((time.time() - start_time) * 1000)
                    
                    return DatabaseDumpResult(
                        name=item.name,
                        engine=item.engine,
                        status='success',
                        size_bytes=final_size,
                        path=str(final_path),
                        took_ms=took_ms,
                        message=f"Dump completed ({dump_size} -> {final_size} bytes)"
                    )
                    
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                    raise Exception(f"Dump operation timed out after {item.timeout_sec} seconds")
                
                finally:
                    if process in self.processes:
                        self.processes.remove(process)
                        
        except Exception as e:
            took_ms = int((time.time() - start_time) * 1000)
            return DatabaseDumpResult(
                name=item.name,
                engine=item.engine,
                status='failed',
                took_ms=took_ms,
                message=f"Dump failed: {str(e)}",
                error=str(e)
            )
    
    def _get_final_dump_path(self, item, filename: str) -> Path:
        """Get the final path for the dump file"""
        engine_dir = self.output_dir / item.engine
        engine_dir.mkdir(exist_ok=True)
        return engine_dir / filename
    
    def dump_all_databases(self, db_config) -> List[DatabaseDumpResult]:
        """Dump all configured databases"""
        if not db_config.enabled:
            return []
        
        results = []
        
        for item in db_config.items:
            logger.info(f"Starting dump for database: {item.name} ({item.engine})")
            
            try:
                if item.engine == 'mysql':
                    result = self.dump_mysql_database(item)
                elif item.engine == 'postgres':
                    result = self.dump_postgres_database(item)
                elif item.engine == 'sqlite':
                    result = self.dump_sqlite_database(item)
                else:
                    result = DatabaseDumpResult(
                        name=item.name,
                        engine=item.engine,
                        status='failed',
                        message=f"Unsupported database engine: {item.engine}",
                        error="Unsupported engine"
                    )
                
                results.append(result)
                
                if result.status == 'success':
                    logger.info(f"✅ {result.name}: {result.message}")
                else:
                    logger.error(f"❌ {result.name}: {result.message}")
                    
            except Exception as e:
                logger.error(f"❌ {item.name}: Unexpected error during dump: {e}")
                results.append(DatabaseDumpResult(
                    name=item.name,
                    engine=item.engine,
                    status='failed',
                    message=f"Unexpected error: {str(e)}",
                    error=str(e)
                ))
        
        return results
    
    def cancel_all_operations(self):
        """Cancel all running database operations"""
        logger.info(f"Cancelling {len(self.processes)} database operations")
        
        for process in self.processes[:]:  # Copy list since we'll modify it
            try:
                if process.poll() is None:  # Still running
                    logger.info(f"Terminating database process PID {process.pid}")
                    process.terminate()
                    
                    # Wait a bit for graceful termination
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        logger.warning(f"Force killing database process PID {process.pid}")
                        process.kill()
                        process.wait()
                        
            except Exception as e:
                logger.error(f"Error cancelling database process: {e}")
            finally:
                if process in self.processes:
                    self.processes.remove(process)
    
    def cleanup_temp_files(self):
        """Clean up temporary files and directories"""
        try:
            if self.temp_dir.exists():
                shutil.rmtree(self.temp_dir)
                logger.debug(f"Cleaned up temp directory: {self.temp_dir}")
        except Exception as e:
            logger.warning(f"Failed to clean up temp directory {self.temp_dir}: {e}")
    
    def get_database_summary(self, results: List[DatabaseDumpResult]) -> Dict[str, Any]:
        """Generate a summary of database backup results"""
        if not results:
            return {
                'enabled': False,
                'total': 0,
                'success': 0,
                'failed': 0,
                'total_size_mb': 0.0
            }
        
        success_count = len([r for r in results if r.status == 'success'])
        failed_count = len([r for r in results if r.status == 'failed'])
        total_size = sum(r.size_bytes for r in results if r.status == 'success')
        
        return {
            'enabled': True,
            'total': len(results),
            'success': success_count,
            'failed': failed_count,
            'total_size_mb': round(total_size / 1024 / 1024, 2),
            'results': [asdict(r) for r in results]
        }