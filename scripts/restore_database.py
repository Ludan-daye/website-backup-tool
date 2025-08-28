#!/usr/bin/env python3
"""
Database Restoration Script
==========================

This script helps restore databases from backup dumps created by the website-backup tool.

Usage:
    python restore_database.py <backup_file> [options]

Examples:
    # Restore MySQL database
    python restore_database.py mysql_mydb_20231215_120000.sql.gz --engine mysql --host localhost --user admin --database mydb_restored
    
    # Restore PostgreSQL database
    python restore_database.py postgresql_mydb_20231215_120000.sql --engine postgres --host localhost --user admin --database mydb_restored
    
    # Restore SQLite database
    python restore_database.py sqlite_mydb_20231215_120000.db --engine sqlite --path ./restored_mydb.db

Security Notes:
- Database passwords are read from environment variables (MYSQL_PWD, PGPASSWORD)
- Never pass passwords as command line arguments
- Ensure proper file permissions on backup files (600)

Requirements:
- MySQL: mysql client (for MySQL databases)
- PostgreSQL: pg_restore or psql client (for PostgreSQL databases)
- SQLite: sqlite3 client (for SQLite databases)
- Python 3.7+ with required dependencies
"""

import argparse
import os
import sys
import subprocess
import shutil
import gzip
import tempfile
import logging
from pathlib import Path
from typing import Optional, Tuple, Dict, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DatabaseRestorer:
    """Database restoration utility"""
    
    def __init__(self):
        self.supported_engines = ['mysql', 'postgres', 'sqlite']
    
    def detect_engine_from_filename(self, filename: str) -> Optional[str]:
        """Detect database engine from backup filename"""
        filename_lower = filename.lower()
        
        if filename_lower.startswith('mysql_'):
            return 'mysql'
        elif filename_lower.startswith('postgresql_') or filename_lower.startswith('postgres_'):
            return 'postgres'
        elif filename_lower.startswith('sqlite_'):
            return 'sqlite'
        
        return None
    
    def is_compressed(self, filepath: Path) -> bool:
        """Check if file is gzip compressed"""
        return filepath.suffix.lower() == '.gz'
    
    def decompress_file(self, compressed_path: Path, output_path: Path) -> bool:
        """Decompress gzip file"""
        try:
            with gzip.open(compressed_path, 'rb') as f_in:
                with open(output_path, 'wb') as f_out:
                    shutil.copyfileobj(f_in, f_out)
            logger.info(f"Decompressed {compressed_path} to {output_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to decompress file: {e}")
            return False
    
    def check_command_exists(self, command: str) -> bool:
        """Check if a command exists in the system PATH"""
        return shutil.which(command) is not None
    
    def restore_mysql(self, backup_file: Path, host: str, user: str, database: str, 
                     port: int = 3306) -> bool:
        """Restore MySQL database from backup"""
        if not self.check_command_exists('mysql'):
            logger.error("MySQL client 'mysql' not found in PATH")
            return False
        
        # Check for password in environment
        if not os.getenv('MYSQL_PWD'):
            logger.error("MySQL password not set in MYSQL_PWD environment variable")
            return False
        
        cmd = [
            'mysql',
            f'--host={host}',
            f'--port={port}',
            f'--user={user}',
            database
        ]
        
        logger.info(f"Restoring MySQL database '{database}' from {backup_file}")
        logger.info(f"Command: {' '.join(cmd[:-1])} [database]")
        
        try:
            with open(backup_file, 'r') as f:
                result = subprocess.run(
                    cmd,
                    stdin=f,
                    capture_output=True,
                    text=True,
                    env=os.environ.copy(),
                    timeout=3600  # 1 hour timeout
                )
            
            if result.returncode == 0:
                logger.info("MySQL database restored successfully")
                return True
            else:
                logger.error(f"MySQL restore failed: {result.stderr}")
                return False
                
        except subprocess.TimeoutExpired:
            logger.error("MySQL restore timed out after 1 hour")
            return False
        except Exception as e:
            logger.error(f"MySQL restore failed: {e}")
            return False
    
    def restore_postgres(self, backup_file: Path, host: str, user: str, database: str,
                        port: int = 5432) -> bool:
        """Restore PostgreSQL database from backup"""
        # Try pg_restore first (for custom format), then psql (for SQL format)
        has_pg_restore = self.check_command_exists('pg_restore')
        has_psql = self.check_command_exists('psql')
        
        if not (has_pg_restore or has_psql):
            logger.error("Neither 'pg_restore' nor 'psql' found in PATH")
            return False
        
        # Check for password in environment
        if not os.getenv('PGPASSWORD'):
            logger.error("PostgreSQL password not set in PGPASSWORD environment variable")
            return False
        
        # Try to determine if it's a custom format dump by trying pg_restore first
        if has_pg_restore:
            cmd = [
                'pg_restore',
                '--verbose',
                '--clean',
                '--if-exists',
                '--no-password',
                f'--host={host}',
                f'--port={port}',
                f'--username={user}',
                f'--dbname={database}',
                str(backup_file)
            ]
            
            logger.info(f"Attempting PostgreSQL custom format restore to database '{database}' from {backup_file}")
            logger.info(f"Command: {' '.join(cmd[:-1])} [backup_file]")
            
            try:
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    env=os.environ.copy(),
                    timeout=3600  # 1 hour timeout
                )
                
                if result.returncode == 0:
                    logger.info("PostgreSQL database restored successfully (custom format)")
                    return True
                else:
                    logger.warning(f"pg_restore failed, trying psql: {result.stderr}")
            
            except subprocess.TimeoutExpired:
                logger.error("PostgreSQL restore timed out after 1 hour")
                return False
            except Exception as e:
                logger.warning(f"pg_restore failed, trying psql: {e}")
        
        # If pg_restore failed or not available, try psql for SQL format
        if has_psql:
            cmd = [
                'psql',
                '--no-password',
                f'--host={host}',
                f'--port={port}',
                f'--username={user}',
                f'--dbname={database}'
            ]
            
            logger.info(f"Attempting PostgreSQL SQL format restore to database '{database}' from {backup_file}")
            logger.info(f"Command: {' '.join(cmd)} < [backup_file]")
            
            try:
                with open(backup_file, 'r') as f:
                    result = subprocess.run(
                        cmd,
                        stdin=f,
                        capture_output=True,
                        text=True,
                        env=os.environ.copy(),
                        timeout=3600  # 1 hour timeout
                    )
                
                if result.returncode == 0:
                    logger.info("PostgreSQL database restored successfully (SQL format)")
                    return True
                else:
                    logger.error(f"PostgreSQL psql restore failed: {result.stderr}")
                    return False
                    
            except subprocess.TimeoutExpired:
                logger.error("PostgreSQL restore timed out after 1 hour")
                return False
            except Exception as e:
                logger.error(f"PostgreSQL psql restore failed: {e}")
                return False
        
        return False
    
    def restore_sqlite(self, backup_file: Path, target_path: Path) -> bool:
        """Restore SQLite database from backup"""
        if not self.check_command_exists('sqlite3'):
            logger.error("SQLite client 'sqlite3' not found in PATH")
            return False
        
        # Check if backup is a .db file (direct copy) or .sql file (SQL dump)
        if backup_file.suffix.lower() == '.db':
            # Direct file copy
            logger.info(f"Copying SQLite database from {backup_file} to {target_path}")
            try:
                shutil.copy2(backup_file, target_path)
                logger.info("SQLite database restored successfully (direct copy)")
                return True
            except Exception as e:
                logger.error(f"SQLite copy failed: {e}")
                return False
        
        elif backup_file.suffix.lower() == '.sql':
            # SQL dump restore
            logger.info(f"Restoring SQLite database from SQL dump {backup_file} to {target_path}")
            
            # Remove target file if it exists
            if target_path.exists():
                target_path.unlink()
            
            cmd = ['sqlite3', str(target_path)]
            
            try:
                with open(backup_file, 'r') as f:
                    result = subprocess.run(
                        cmd,
                        stdin=f,
                        capture_output=True,
                        text=True,
                        timeout=3600  # 1 hour timeout
                    )
                
                if result.returncode == 0:
                    logger.info("SQLite database restored successfully (SQL dump)")
                    return True
                else:
                    logger.error(f"SQLite restore failed: {result.stderr}")
                    return False
                    
            except subprocess.TimeoutExpired:
                logger.error("SQLite restore timed out after 1 hour")
                return False
            except Exception as e:
                logger.error(f"SQLite restore failed: {e}")
                return False
        
        else:
            logger.error(f"Unsupported SQLite backup file format: {backup_file.suffix}")
            return False
    
    def restore_database(self, backup_path: Path, engine: str, **kwargs) -> bool:
        """Main database restoration method"""
        if engine not in self.supported_engines:
            logger.error(f"Unsupported database engine: {engine}")
            return False
        
        if not backup_path.exists():
            logger.error(f"Backup file does not exist: {backup_path}")
            return False
        
        # Handle compressed files
        working_file = backup_path
        temp_file = None
        
        if self.is_compressed(backup_path):
            logger.info("Backup file is compressed, decompressing...")
            temp_file = Path(tempfile.mktemp(suffix='.sql'))
            if not self.decompress_file(backup_path, temp_file):
                return False
            working_file = temp_file
        
        try:
            if engine == 'mysql':
                return self.restore_mysql(
                    working_file,
                    kwargs.get('host', 'localhost'),
                    kwargs.get('user', 'root'),
                    kwargs['database'],
                    kwargs.get('port', 3306)
                )
            elif engine == 'postgres':
                return self.restore_postgres(
                    working_file,
                    kwargs.get('host', 'localhost'),
                    kwargs.get('user', 'postgres'),
                    kwargs['database'],
                    kwargs.get('port', 5432)
                )
            elif engine == 'sqlite':
                return self.restore_sqlite(working_file, Path(kwargs['path']))
        
        finally:
            # Clean up temporary file
            if temp_file and temp_file.exists():
                temp_file.unlink()
                logger.info(f"Cleaned up temporary file: {temp_file}")


def main():
    parser = argparse.ArgumentParser(
        description='Restore database from backup dump',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    
    parser.add_argument('backup_file', type=str, help='Path to backup file')
    parser.add_argument('--engine', type=str, choices=['mysql', 'postgres', 'sqlite'],
                       help='Database engine (auto-detected if not specified)')
    
    # MySQL/PostgreSQL options
    parser.add_argument('--host', type=str, default='localhost', help='Database host')
    parser.add_argument('--port', type=int, help='Database port (3306 for MySQL, 5432 for PostgreSQL)')
    parser.add_argument('--user', type=str, help='Database username')
    parser.add_argument('--database', type=str, help='Target database name')
    
    # SQLite options
    parser.add_argument('--path', type=str, help='Target SQLite database file path')
    
    # General options
    parser.add_argument('--dry-run', action='store_true', help='Show what would be done without executing')
    parser.add_argument('--verbose', '-v', action='store_true', help='Enable verbose logging')
    
    args = parser.parse_args()
    
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    backup_path = Path(args.backup_file)
    
    # Auto-detect engine if not specified
    engine = args.engine
    if not engine:
        engine = DatabaseRestorer().detect_engine_from_filename(backup_path.name)
        if not engine:
            logger.error("Could not auto-detect database engine from filename. Please specify --engine")
            sys.exit(1)
        logger.info(f"Auto-detected database engine: {engine}")
    
    # Validate required arguments based on engine
    if engine in ['mysql', 'postgres']:
        if not args.user:
            default_user = 'root' if engine == 'mysql' else 'postgres'
            logger.warning(f"No username specified, using default: {default_user}")
            args.user = default_user
        
        if not args.database:
            logger.error(f"Database name (--database) is required for {engine}")
            sys.exit(1)
        
        if not args.port:
            args.port = 3306 if engine == 'mysql' else 5432
            logger.info(f"Using default port: {args.port}")
    
    elif engine == 'sqlite':
        if not args.path:
            logger.error("Target database path (--path) is required for SQLite")
            sys.exit(1)
    
    if args.dry_run:
        print(f"DRY RUN: Would restore {engine} database from {backup_path}")
        if engine in ['mysql', 'postgres']:
            print(f"Target: {args.user}@{args.host}:{args.port}/{args.database}")
        elif engine == 'sqlite':
            print(f"Target: {args.path}")
        sys.exit(0)
    
    # Create restorer and execute
    restorer = DatabaseRestorer()
    
    restore_kwargs = {}
    if engine in ['mysql', 'postgres']:
        restore_kwargs.update({
            'host': args.host,
            'port': args.port,
            'user': args.user,
            'database': args.database
        })
    elif engine == 'sqlite':
        restore_kwargs['path'] = args.path
    
    success = restorer.restore_database(backup_path, engine, **restore_kwargs)
    
    if success:
        logger.info("Database restoration completed successfully!")
        sys.exit(0)
    else:
        logger.error("Database restoration failed!")
        sys.exit(1)


if __name__ == '__main__':
    main()