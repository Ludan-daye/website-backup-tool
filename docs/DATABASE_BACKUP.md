# Database Backup Documentation

The website-backup tool supports comprehensive database backup functionality for MySQL, PostgreSQL, and SQLite databases. This document covers configuration, usage, and restoration procedures.

## Table of Contents

1. [Overview](#overview)
2. [Configuration](#configuration)
3. [Security](#security)
4. [CLI Commands](#cli-commands)
5. [API Endpoints](#api-endpoints)
6. [Restoration](#restoration)
7. [Troubleshooting](#troubleshooting)
8. [Examples](#examples)

## Overview

Database backup is integrated into the main backup workflow and can also be run independently. The system supports:

- **MySQL** - Full database dumps using `mysqldump`
- **PostgreSQL** - Custom and SQL format dumps using `pg_dump`
- **SQLite** - File copy and SQL export using `sqlite3`

### Features

- **Multi-database support**: Backup multiple databases of different types
- **Secure credential handling**: Passwords via environment variables only
- **Compression**: Optional gzip compression for smaller backup files
- **Timeout management**: Configurable timeout for large databases
- **Table exclusion**: Skip specific tables from backup
- **Validation**: Configuration validation and connection testing
- **Integration**: Seamlessly integrated with file backups

## Configuration

### Basic Configuration

Database backup is configured in your `config.yml` file:

```yaml
database:
  enabled: true
  items:
    - name: "main_db"
      engine: "mysql"
      host: "localhost"
      port: 3306
      user: "backup_user"
      database: "myapp_production"
      password_env: "MYSQL_BACKUP_PASSWORD"
      compress: true
      timeout_sec: 600
      ignore_tables: ["logs", "temp_data"]
      
    - name: "analytics_db"
      engine: "postgres"
      host: "db.example.com"
      port: 5432
      user: "postgres"
      database: "analytics"
      password_env: "POSTGRES_PASSWORD"
      compress: true
      timeout_sec: 1800
      
    - name: "local_cache"
      engine: "sqlite"
      path: "/var/lib/myapp/cache.db"
      compress: true
      timeout_sec: 300
```

### Configuration Fields

#### Global Settings

- `enabled` (boolean): Enable/disable database backup functionality
- `items` (array): List of database configurations

#### Database Item Configuration

**Common Fields:**
- `name` (string, required): Unique identifier for the database
- `engine` (string, required): Database type (`mysql`, `postgres`, `sqlite`)
- `compress` (boolean, default: true): Enable gzip compression
- `timeout_sec` (integer, default: 300): Backup timeout in seconds
- `ignore_tables` (array, optional): Tables to exclude from backup

**MySQL/PostgreSQL Fields:**
- `host` (string, required): Database server hostname
- `port` (integer, optional): Database port (3306 for MySQL, 5432 for PostgreSQL)
- `user` (string, required): Database username
- `database` (string, required): Database name
- `password_env` (string, required): Environment variable containing password

**SQLite Fields:**
- `path` (string, required): Full path to SQLite database file

### Legacy Configuration Support

The system supports legacy single-database configuration for backward compatibility:

```yaml
database:
  enabled: true
  type: "mysql"
  host: "localhost"
  port: 3306
  username: "user"
  database: "mydb"
  # Will be automatically converted to new format
```

## Security

### Password Management

**CRITICAL**: Never store database passwords in configuration files. Always use environment variables:

```bash
# Set environment variables before running backup
export MYSQL_BACKUP_PASSWORD="your_mysql_password"
export POSTGRES_PASSWORD="your_postgres_password"

# Run backup
backup run
```

### Recommended Environment Variables

- `MYSQL_PWD`: MySQL password (standard MySQL environment variable)
- `PGPASSWORD`: PostgreSQL password (standard PostgreSQL environment variable)
- Custom variables as specified in your `password_env` configuration

### File Permissions

Database backup files are created with restricted permissions (600) for security:

```bash
# Backup files are created with:
chmod 600 /path/to/backup/mysql_mydb_20231215_120000.sql.gz
```

### Best Practices

1. **Dedicated backup user**: Create a dedicated database user with minimal required permissions
2. **Network security**: Use secure connections (SSL/TLS) when backing up remote databases
3. **Storage encryption**: Consider encrypting backup storage locations
4. **Access control**: Restrict access to backup files and scripts
5. **Password rotation**: Regularly rotate database passwords

## CLI Commands

### Database Validation

Validate your database configuration:

```bash
# Validate all database configurations
backup database validate

# Sample output:
✅ Database configuration is valid!
📊 Found 3 database(s):
   🗄️ main_db (mysql)
      🔗 Host: localhost:3306
      🗃️ Database: myapp_production
      👤 User: backup_user
      🔑 Password: ✅ Environment variable set
```

### Connection Testing

Test database connections without performing backups:

```bash
# Test all configured databases
backup database test

# Test specific database
backup database test --name main_db

# Sample output:
🔧 Testing database connections...
📊 Found 2 database(s) to test

🗄️ Testing main_db (mysql):
   ✅ Connection successful!
   📋 Version: MySQL 8.0.35
   
🗄️ Testing analytics_db (postgres):
   ✅ Connection successful!
   📋 Version: PostgreSQL 14.9
   
🎉 All 2 database connection(s) successful!
```

### Manual Database Backup

Create database backups independently of file backups:

```bash
# Backup all configured databases
backup database dump

# Backup specific database
backup database dump --name main_db

# Custom output directory
backup database dump --output-dir /custom/backup/path

# Dry run (show what would be backed up)
backup database dump --dry-run

# Sample output:
🚀 Starting database dump operation...
📁 Output directory: /home/user/db_dumps/20231215_120000
📊 Found 2 database(s) to dump

🗄️ main_db (mysql):
   ✅ Dump successful!
   📁 Output: mysql_main_db_20231215_120000.sql.gz
   📏 Size: 125.3MB
   ⏱️  Duration: 45s

🗄️ analytics_db (postgres):
   ✅ Dump successful!
   📁 Output: postgresql_analytics_db_20231215_120000.sql
   📏 Size: 2.1GB
   ⏱️  Duration: 180s

🎉 All 2 database dump(s) completed successfully!
```

## API Endpoints

The system provides REST API endpoints for database management:

### Get Database Configuration

```http
GET /api/database/config
X-Admin-Token: your-admin-token
```

Response:
```json
{
  "success": true,
  "message": "Database configuration retrieved",
  "data": {
    "enabled": true,
    "items": [
      {
        "name": "main_db",
        "engine": "mysql",
        "host": "localhost",
        "port": 3306,
        "user": "backup_user",
        "database": "myapp_production",
        "compress": true,
        "timeout_sec": 600,
        "ignore_tables": ["logs"],
        "password_env_set": true
      }
    ]
  }
}
```

### Validate Database Configuration

```http
POST /api/database/validate
X-Admin-Token: your-admin-token
```

### Test Database Connections

```http
POST /api/database/test
Content-Type: application/json
X-Admin-Token: your-admin-token

{
  "name": "main_db"  // Optional: test specific database
}
```

### Create Database Dumps

```http
POST /api/database/dump
Content-Type: application/json
X-Admin-Token: your-admin-token

{
  "name": "main_db"  // Optional: dump specific database
}
```

## Restoration

### Using the Restoration Script

The included restoration script (`scripts/restore_database.py`) helps restore databases from backup files:

#### MySQL Restoration

```bash
# Set password environment variable
export MYSQL_PWD="your_password"

# Restore MySQL database
python scripts/restore_database.py \
    mysql_main_db_20231215_120000.sql.gz \
    --engine mysql \
    --host localhost \
    --user backup_user \
    --database myapp_restored
```

#### PostgreSQL Restoration

```bash
# Set password environment variable
export PGPASSWORD="your_password"

# Restore PostgreSQL database (custom format)
python scripts/restore_database.py \
    postgresql_analytics_20231215_120000.sql \
    --engine postgres \
    --host localhost \
    --user postgres \
    --database analytics_restored

# The script automatically detects format and uses appropriate tool
```

#### SQLite Restoration

```bash
# Restore SQLite database
python scripts/restore_database.py \
    sqlite_cache_20231215_120000.db \
    --engine sqlite \
    --path /path/to/restored_cache.db
```

#### Script Features

- **Auto-detection**: Automatically detects database engine from filename
- **Format handling**: Supports compressed (.gz) and uncompressed files
- **Multiple formats**: Handles different PostgreSQL dump formats automatically
- **Dry-run mode**: Preview restoration without executing
- **Comprehensive logging**: Detailed logging for troubleshooting

### Manual Restoration

If you prefer manual restoration:

#### MySQL

```bash
# Decompress if needed
gunzip mysql_main_db_20231215_120000.sql.gz

# Restore
mysql -h localhost -u backup_user -p myapp_restored < mysql_main_db_20231215_120000.sql
```

#### PostgreSQL

```bash
# For custom format dumps
pg_restore -h localhost -U postgres -d analytics_restored postgresql_analytics_20231215_120000.sql

# For SQL format dumps
psql -h localhost -U postgres -d analytics_restored -f postgresql_analytics_20231215_120000.sql
```

#### SQLite

```bash
# For .db files (direct copy)
cp sqlite_cache_20231215_120000.db /path/to/restored_cache.db

# For .sql files
sqlite3 /path/to/restored_cache.db < sqlite_cache_20231215_120000.sql
```

## Troubleshooting

### Common Issues

#### Connection Failures

**Symptom**: `Connection failed: Access denied for user`

**Solutions**:
1. Verify environment variable is set correctly
2. Check database user permissions
3. Ensure network connectivity to database host
4. Verify host, port, and database name in configuration

#### Timeout Errors

**Symptom**: `Database backup timed out`

**Solutions**:
1. Increase `timeout_sec` in configuration for large databases
2. Use `ignore_tables` to exclude large, non-essential tables
3. Consider backing up during low-traffic periods
4. Check database server resources

#### Permission Errors

**Symptom**: `Permission denied` or `Access denied`

**Solutions**:
1. Ensure backup user has required privileges:
   - MySQL: `SELECT`, `SHOW VIEW`, `TRIGGER`, `LOCK TABLES`
   - PostgreSQL: `SELECT` on all tables, `USAGE` on schemas
   - SQLite: Read access to database file
2. Check file system permissions for SQLite files
3. Verify backup output directory is writable

#### Command Not Found

**Symptom**: `mysqldump: command not found`

**Solutions**:
1. Install required database clients:
   - MySQL: `mysql-client` package
   - PostgreSQL: `postgresql-client` package
   - SQLite: `sqlite3` package
2. Ensure client tools are in system PATH
3. For containers, install clients in the container image

### Debugging

Enable verbose logging for detailed debugging:

```bash
# CLI debugging
backup database test --verbose

# Script debugging
python scripts/restore_database.py --verbose backup_file.sql
```

Check log files for detailed error information:

```bash
# Check application logs
tail -f /var/log/website-backup.log

# Check system logs
journalctl -u website-backup -f
```

## Examples

### Complete MySQL Setup

1. **Create backup user**:
```sql
CREATE USER 'backup_user'@'%' IDENTIFIED BY 'secure_password';
GRANT SELECT, SHOW VIEW, TRIGGER, LOCK TABLES ON myapp_production.* TO 'backup_user'@'%';
FLUSH PRIVILEGES;
```

2. **Configuration**:
```yaml
database:
  enabled: true
  items:
    - name: "production_db"
      engine: "mysql"
      host: "db.company.com"
      port: 3306
      user: "backup_user"
      database: "myapp_production"
      password_env: "MYSQL_BACKUP_PASSWORD"
      compress: true
      timeout_sec: 1200
      ignore_tables: ["sessions", "cache", "logs"]
```

3. **Environment setup**:
```bash
export MYSQL_BACKUP_PASSWORD="secure_password"
```

4. **Test and run**:
```bash
# Test connection
backup database test --name production_db

# Run backup
backup run  # Includes database backup
# OR
backup database dump --name production_db
```

### Multi-Database Environment

Configuration for mixed database environment:

```yaml
database:
  enabled: true
  items:
    # Primary MySQL database
    - name: "main_mysql"
      engine: "mysql"
      host: "mysql.internal"
      port: 3306
      user: "backup"
      database: "application"
      password_env: "MYSQL_PASSWORD"
      compress: true
      timeout_sec: 1800
      ignore_tables: ["audit_logs", "sessions"]
    
    # Analytics PostgreSQL database
    - name: "analytics_pg"
      engine: "postgres"
      host: "postgres.internal"
      port: 5432
      user: "postgres"
      database: "analytics"
      password_env: "POSTGRES_PASSWORD"
      compress: true
      timeout_sec: 3600
    
    # Local SQLite cache
    - name: "local_cache"
      engine: "sqlite"
      path: "/var/lib/app/cache.db"
      compress: false
      timeout_sec: 300
    
    # Configuration database
    - name: "config_db"
      engine: "sqlite"
      path: "/etc/app/config.db"
      compress: true
      timeout_sec: 60
```

Environment variables:
```bash
export MYSQL_PASSWORD="mysql_backup_password"
export POSTGRES_PASSWORD="postgres_backup_password"
```

### Container Deployment

For containerized environments, ensure database clients are available:

```dockerfile
# Dockerfile additions for database backup support
RUN apt-get update && apt-get install -y \
    mysql-client \
    postgresql-client \
    sqlite3 \
    gzip \
    && rm -rf /var/lib/apt/lists/*

# Set environment variables (use secrets in production)
ENV MYSQL_PASSWORD=""
ENV POSTGRES_PASSWORD=""
```

Docker Compose:
```yaml
services:
  backup:
    build: .
    environment:
      - MYSQL_PASSWORD_FILE=/run/secrets/mysql_password
      - POSTGRES_PASSWORD_FILE=/run/secrets/postgres_password
    secrets:
      - mysql_password
      - postgres_password
    volumes:
      - backup_data:/app/backups
      
secrets:
  mysql_password:
    file: ./secrets/mysql_password.txt
  postgres_password:
    file: ./secrets/postgres_password.txt
```

This completes the comprehensive database backup documentation. The system provides robust, secure, and flexible database backup capabilities with extensive configuration options and recovery tools.