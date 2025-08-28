# Database Backup Quick Start Guide

Get started with database backups in 5 minutes.

## 1. Configuration

Add database configuration to your `config.yml`:

```yaml
database:
  enabled: true
  items:
    - name: "my_db"
      engine: "mysql"          # or "postgres", "sqlite"
      host: "localhost"
      port: 3306
      user: "backup_user"
      database: "my_database"
      password_env: "DB_PASSWORD"
      compress: true
```

## 2. Set Password

Never put passwords in config files. Use environment variables:

```bash
export DB_PASSWORD="your_database_password"
```

## 3. Test Connection

```bash
backup database test
```

## 4. Create Backup

```bash
# Include in regular backup
backup run

# Database only
backup database dump
```

## 5. Restore Database

```bash
# Set password
export DB_PASSWORD="your_password"

# Restore
python scripts/restore_database.py \
    mysql_my_db_20231215_120000.sql.gz \
    --engine mysql \
    --host localhost \
    --user backup_user \
    --database my_database_restored
```

## Database Engine Examples

### MySQL
```yaml
- name: "mysql_db"
  engine: "mysql"
  host: "localhost"
  port: 3306
  user: "backup_user"
  database: "myapp"
  password_env: "MYSQL_PWD"
```

### PostgreSQL
```yaml
- name: "postgres_db"
  engine: "postgres"
  host: "localhost"
  port: 5432
  user: "postgres"
  database: "myapp"
  password_env: "PGPASSWORD"
```

### SQLite
```yaml
- name: "sqlite_db"
  engine: "sqlite"
  path: "/var/lib/app/data.db"
```

## Common Commands

```bash
# Validate configuration
backup database validate

# Test all connections
backup database test

# Test specific database
backup database test --name mysql_db

# Backup all databases
backup database dump

# Backup specific database
backup database dump --name mysql_db

# Backup with custom output directory
backup database dump --output-dir /custom/path

# Dry run (preview only)
backup database dump --dry-run
```

## Environment Variables

Set these before running backups:

```bash
# MySQL
export MYSQL_PWD="mysql_password"

# PostgreSQL
export PGPASSWORD="postgres_password"

# Custom (as specified in config)
export MY_DB_PASSWORD="custom_password"
```

## Restoration

The restoration script auto-detects database type from filename:

```bash
# Auto-detected restoration
python scripts/restore_database.py backup_file.sql.gz \
    --host localhost \
    --user username \
    --database target_db

# Manual engine specification
python scripts/restore_database.py backup_file.sql.gz \
    --engine postgres \
    --host localhost \
    --user postgres \
    --database target_db

# SQLite restoration
python scripts/restore_database.py sqlite_backup.db \
    --path /path/to/restored.db
```

## Troubleshooting

### Connection Issues
- Check environment variables are set
- Verify host, port, username, database name
- Test with database client tools first

### Permission Issues
- Ensure backup user has SELECT permissions
- For SQLite, check file read permissions
- Verify backup output directory is writable

### Timeout Issues
- Increase `timeout_sec` in configuration
- Use `ignore_tables` for large non-essential tables
- Run during low-traffic periods

## Security Checklist

- ✅ Passwords via environment variables only
- ✅ Dedicated backup user with minimal permissions
- ✅ Secure network connections (SSL/TLS)
- ✅ Encrypted backup storage
- ✅ Regular password rotation
- ✅ Restricted access to backup files (600 permissions)

## Next Steps

- Read full documentation: [`DATABASE_BACKUP.md`](DATABASE_BACKUP.md)
- Set up monitoring and alerting for backup failures
- Test restoration procedures regularly
- Consider automated backup cleanup policies
- Implement backup verification procedures