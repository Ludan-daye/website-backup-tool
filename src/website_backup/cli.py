import sys
import logging
import click
from pathlib import Path
from pydantic import ValidationError

from . import __version__
from .config import AppConfig
from .backup import BackupExecutor
from .github_client import GitHubClient
from .scheduler import BackupScheduler, setup_logging_for_daemon, ScheduleValidator
from .state import state_manager
from .schedule_state import schedule_state_manager
from .database_backup import DatabaseDumpExecutor


@click.group()
@click.version_option(version=__version__)
def cli():
    """Website to GitHub Backup Tool"""
    pass


@cli.command()
@click.option(
    '-c', '--config',
    type=click.Path(exists=True, path_type=Path),
    default=Path('config.yml'),
    help='Configuration file path (default: config.yml)'
)
@click.option(
    '--dry-run',
    is_flag=True,
    help='Show what would be backed up without actually doing it'
)
@click.option(
    '--no-push',
    is_flag=True,
    help='Skip pushing to GitHub (local backup only)'
)
def run(config: Path, dry_run: bool, no_push: bool):
    """Run backup operation"""
    try:
        # Load and validate configuration
        app_config = AppConfig.from_yaml(config)
        
        # Validate paths
        valid_paths = app_config.validate_paths()
        
        # Print configuration summary
        click.echo(f"🔧 Configuration loaded from: {config}")
        click.echo(f"📁 GitHub Repository: {app_config.github.repo}")
        click.echo(f"🌿 Target Branch: {app_config.github.branch}")
        click.echo(f"📂 Backup Paths ({len(valid_paths)}):")
        
        for path in valid_paths:
            click.echo(f"   • {path}")
        
        # Show include/exclude patterns
        if app_config.backup.include != ["*"]:
            click.echo(f"✅ Include patterns: {', '.join(app_config.backup.include)}")
        
        if app_config.backup.exclude:
            click.echo(f"❌ Exclude patterns: {', '.join(app_config.backup.exclude)}")
        
        # Show scheduling info
        if app_config.backup.cron:
            click.echo(f"⏰ Scheduled: {app_config.backup.cron}")
        
        # Show database backup info
        if app_config.database.enabled:
            click.echo(f"🗄️ Database backup enabled: {app_config.database.type}")
        
        # Show options
        options = []
        if app_config.backup.compress:
            options.append("compression")
        if app_config.backup.incremental:
            options.append("incremental")
        
        if options:
            click.echo(f"⚙️ Options: {', '.join(options)}")
        
        # 设置日志
        _setup_logging(app_config.log_level)
        
        # 创建备份执行器
        executor = BackupExecutor(app_config)
        push_to_github = not no_push
        
        if dry_run:
            click.echo("\n🔍 DRY RUN MODE - Scanning files...")
            
            # 执行文件扫描和GitHub验证
            result = executor.create_backup(dry_run=True, push_to_github=push_to_github)
            
            # 显示扫描结果
            try:
                files_by_path, stats = executor.scanner.scan_paths(app_config.backup.paths)
                executor.print_scan_summary(files_by_path, stats, dry_run=True, change_summary=result.change_summary)
                
                # 显示GitHub验证结果
                if push_to_github and result.github_result:
                    if result.github_result.success:
                        click.echo(f"\n✅ GitHub: {result.github_result.message}")
                        repo_info = f"https://github.com/{app_config.github.repo}/tree/{app_config.github.branch}"
                        click.echo(f"🔗 Target: {repo_info}")
                    else:
                        click.echo(f"\n❌ GitHub validation failed: {result.github_result.message}", err=True)
                        sys.exit(1)
                elif no_push:
                    click.echo(f"\n⏭️  GitHub push disabled (--no-push)")
                
            except Exception as e:
                click.echo(f"❌ Scan failed: {e}", err=True)
                sys.exit(1)
        else:
            click.echo(f"\n🚀 Starting backup operation...")
            if not push_to_github:
                click.echo("⏭️  GitHub push disabled (--no-push)")
            
            # 执行实际备份
            result = executor.create_backup(dry_run=False, push_to_github=push_to_github)
            
            if result.success:
                if result.skipped_no_changes:
                    # 增量备份跳过情况
                    click.echo(f"⏭️  Backup skipped - no changes detected!")
                    if result.change_summary:
                        click.echo(f"📊 Summary: {result.change_summary}")
                    click.echo(f"💾 State preserved for next incremental backup")
                else:
                    # 正常备份完成
                    click.echo(f"✅ Backup completed successfully!")
                    click.echo(f"📄 Files processed: {result.files_processed}")
                    click.echo(f"📦 Total size: {result.total_size_mb}MB")
                    
                    # 显示增量信息
                    if result.change_summary:
                        click.echo(f"📊 Changes: {result.change_summary}")
                    
                    if result.archive_path:
                        click.echo(f"📁 Local output: {result.archive_path}")
                    
                    # 显示GitHub结果
                    if result.github_result:
                        if result.github_result.success:
                            click.echo(f"🚀 GitHub: {result.github_result.message}")
                            if result.github_result.commit_hash:
                                click.echo(f"📝 Commit: {result.github_result.commit_hash[:8]}")
                            repo_url = f"https://github.com/{app_config.github.repo}/tree/{app_config.github.branch}"
                            click.echo(f"🔗 View at: {repo_url}")
                        else:
                            click.echo(f"⚠️  GitHub push failed: {result.github_result.message}", err=True)
                        
            else:
                click.echo(f"❌ Backup failed: {result.error_message}", err=True)
                sys.exit(1)
            
    except FileNotFoundError as e:
        click.echo(f"❌ Error: {e}", err=True)
        sys.exit(1)
    except ValidationError as e:
        click.echo("❌ Configuration validation failed:", err=True)
        for error in e.errors():
            field = " -> ".join(str(x) for x in error['loc'])
            click.echo(f"   {field}: {error['msg']}", err=True)
        sys.exit(1)
    except ValueError as e:
        click.echo(f"❌ Error: {e}", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"❌ Unexpected error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.option(
    '-c', '--config',
    type=click.Path(exists=True, path_type=Path),
    default=Path('config.yml'),
    help='Configuration file path (default: config.yml)'
)
def validate(config: Path):
    """Validate configuration file"""
    try:
        app_config = AppConfig.from_yaml(config)
        valid_paths = app_config.validate_paths()
        
        click.echo(f"✅ Configuration is valid!")
        click.echo(f"📁 Repository: {app_config.github.repo}")
        click.echo(f"📂 Valid paths: {len(valid_paths)}")
        
        if app_config.database.enabled:
            click.echo(f"🗄️ Database backup: {app_config.database.type}")
            
    except FileNotFoundError as e:
        click.echo(f"❌ Error: {e}", err=True)
        sys.exit(1)
    except ValidationError as e:
        click.echo("❌ Configuration validation failed:", err=True)
        for error in e.errors():
            field = " -> ".join(str(x) for x in error['loc'])
            click.echo(f"   {field}: {error['msg']}", err=True)
        sys.exit(1)
    except ValueError as e:
        click.echo(f"❌ Error: {e}", err=True)
        sys.exit(1)


@cli.command()
def version():
    """Show version information"""
    click.echo(f"Website Backup Tool v{__version__}")


@cli.command()
@click.option(
    '-c', '--config',
    type=click.Path(exists=True, path_type=Path),
    default=Path('config.yml'),
    help='Configuration file path (default: config.yml)'
)
def test_github(config: Path):
    """Test GitHub connection and repository access"""
    try:
        # Load configuration
        app_config = AppConfig.from_yaml(config)
        
        click.echo(f"🔧 Testing GitHub connection...")
        click.echo(f"📁 Repository: {app_config.github.repo}")
        click.echo(f"🌿 Branch: {app_config.github.branch}")
        
        # Create GitHub client
        github_client = GitHubClient(
            app_config.github.repo,
            app_config.github.branch,
            app_config.github.token
        )
        
        # Validate credentials
        result = github_client.validate_credentials()
        
        if result.success:
            click.echo(f"✅ {result.message}")
            
            # Show repository info
            repo_info = github_client.get_repo_info()
            click.echo(f"🔗 Repository URL: {repo_info['repo_url']}")
            click.echo(f"🌿 Branch URL: {repo_info['branch_url']}")
            
            click.echo(f"\n🎉 GitHub connection test successful!")
        else:
            click.echo(f"❌ GitHub connection failed: {result.message}", err=True)
            sys.exit(1)
            
    except FileNotFoundError as e:
        click.echo(f"❌ Error: {e}", err=True)
        sys.exit(1)
    except ValidationError as e:
        click.echo("❌ Configuration validation failed:", err=True)
        for error in e.errors():
            field = " -> ".join(str(x) for x in error['loc'])
            click.echo(f"   {field}: {error['msg']}", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"❌ Unexpected error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.option(
    '-c', '--config',
    type=click.Path(exists=True, path_type=Path),
    default=Path('config.yml'),
    help='Configuration file path (default: config.yml)'
)
@click.option(
    '--once',
    is_flag=True,
    help='Run backup once and exit (no scheduling)'
)
@click.option(
    '--list-jobs',
    is_flag=True,
    help='List scheduled jobs and exit'
)
def daemon(config: Path, once: bool, list_jobs: bool):
    """Run backup daemon with scheduling"""
    try:
        # Load configuration
        app_config = AppConfig.from_yaml(config)
        
        # Setup logging for daemon
        setup_logging_for_daemon(app_config)
        
        # Create scheduler
        scheduler = BackupScheduler(app_config)
        
        if list_jobs:
            # List jobs (create temporary scheduler to show config)
            click.echo("📋 Scheduled backup jobs:")
            if app_config.schedule.enabled:
                cron_expr = app_config.schedule.cron or getattr(app_config.backup, 'cron', None)
                if cron_expr:
                    click.echo(f"   Backup Job: {cron_expr} ({app_config.schedule.timezone})")
                    click.echo(f"   Repository: {app_config.github.repo}:{app_config.github.branch}")
                else:
                    click.echo("   No cron expression configured")
            else:
                click.echo("   Scheduling is disabled")
            return
        
        if once:
            click.echo("🚀 Running backup once...")
        else:
            if not app_config.schedule.enabled:
                click.echo("❌ Scheduling is disabled in configuration", err=True)
                click.echo("   Enable it with: schedule.enabled = true")
                sys.exit(1)
            
            cron_expr = app_config.schedule.cron or getattr(app_config.backup, 'cron', None)
            if not cron_expr:
                click.echo("❌ No cron expression configured", err=True)
                click.echo("   Set schedule.cron in your configuration file")
                sys.exit(1)
            
            click.echo("🤖 Starting backup daemon...")
            click.echo(f"📅 Schedule: {cron_expr} ({app_config.schedule.timezone})")
            click.echo(f"📁 Repository: {app_config.github.repo}:{app_config.github.branch}")
            click.echo("💡 Press Ctrl+C to stop")
        
        # Start daemon
        scheduler.start_daemon(run_once=once)
        
    except FileNotFoundError as e:
        click.echo(f"❌ Error: {e}", err=True)
        sys.exit(1)
    except ValidationError as e:
        click.echo("❌ Configuration validation failed:", err=True)
        for error in e.errors():
            field = " -> ".join(str(x) for x in error['loc'])
            click.echo(f"   {field}: {error['msg']}", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"❌ Unexpected error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.option(
    '--limit',
    default=10,
    help='Number of recent runs to show (default: 10)'
)
def status(limit: int):
    """Show backup status and recent runs"""
    try:
        click.echo("📊 Backup Status Report")
        click.echo("=" * 50)
        
        # 获取统计摘要
        stats = state_manager.get_stats_summary(limit)
        
        # 显示总体统计
        click.echo(f"📈 Overall Statistics (last {limit} runs):")
        click.echo(f"   Total runs: {stats['total_runs']}")
        
        if stats['total_runs'] > 0:
            click.echo(f"   Successful: {stats['successful_runs']}")
            click.echo(f"   Failed: {stats['failed_runs']}")
            click.echo(f"   Success rate: {stats['success_rate']:.1f}%")
            click.echo(f"   Average duration: {stats['average_duration']}s")
            click.echo(f"   Total files backed up: {stats['total_files']}")
            click.echo(f"   Total size: {stats['total_size_mb']}MB")
        else:
            click.echo(f"   No backup runs found yet.")
            click.echo(f"   Run 'backup run' or 'backup daemon --once' to start.")
        
        # 显示最后一次运行
        if stats['last_run']:
            last_run = stats['last_run']
            click.echo(f"\n🔄 Last Run:")
            click.echo(f"   Run ID: {last_run['run_id']}")
            click.echo(f"   Status: {last_run['status']}")
            click.echo(f"   Start time: {last_run['start_time']}")
            if last_run['end_time']:
                click.echo(f"   Duration: {last_run.get('duration', 0):.1f}s")
            click.echo(f"   Files processed: {last_run['files_processed']}")
            click.echo(f"   Size: {last_run.get('total_size_mb', 0)}MB")
            if last_run.get('github_pushed'):
                click.echo(f"   GitHub: ✅ Pushed")
                if last_run.get('commit_hash'):
                    click.echo(f"   Commit: {last_run['commit_hash'][:8]}")
            
        # 显示最近错误
        if stats['recent_errors']:
            click.echo(f"\n⚠️  Recent Errors:")
            for i, error in enumerate(stats['recent_errors'][:3], 1):
                click.echo(f"   {i}. {error}")
        
        # 显示最近运行历史
        recent_runs = state_manager.get_recent_runs(min(limit, 5))
        if recent_runs:
            click.echo(f"\n📋 Recent Runs:")
            for run in recent_runs:
                status_icon = "✅" if run.status.value == "success" else "❌" if run.status.value == "failed" else "🔄"
                duration_str = f"({run.duration:.1f}s)" if run.duration else ""
                click.echo(f"   {status_icon} {run.run_id}: {run.status.value} {duration_str}")
        
        # 检查锁文件状态
        if state_manager.lock_file.exists():
            click.echo(f"\n🔒 Lock Status: Active (another instance may be running)")
        else:
            click.echo(f"\n🔓 Lock Status: Available")
        
    except Exception as e:
        click.echo(f"❌ Failed to get status: {e}", err=True)
        sys.exit(1)


@cli.group()
def schedule():
    """Schedule management commands"""
    pass


@schedule.command()
@click.option(
    '-c', '--config',
    type=click.Path(exists=True, path_type=Path),
    default=Path('config.yml'),
    help='Configuration file path (default: config.yml)'
)
def show(config: Path):
    """Show current schedule configuration"""
    try:
        # Load configuration
        app_config = AppConfig.from_yaml(config)
        
        # Get effective state
        schedule_state = schedule_state_manager.get_effective_state(app_config.schedule)
        
        click.echo("📅 Schedule Configuration")
        click.echo("=" * 40)
        
        # Basic info
        status_icon = "✅" if schedule_state.enabled else "❌"
        click.echo(f"Status: {status_icon} {'Enabled' if schedule_state.enabled else 'Disabled'}")
        click.echo(f"Cron: {schedule_state.cron or 'Not set'}")
        click.echo(f"Timezone: {schedule_state.timezone}")
        click.echo(f"Source: {schedule_state.source}")
        
        # Advanced options
        if schedule_state.jitter_sec > 0:
            click.echo(f"Jitter: {schedule_state.jitter_sec}s")
        click.echo(f"Misfire policy: {schedule_state.misfire_policy}")
        click.echo(f"Max instances: {schedule_state.max_instances}")
        
        # Runtime info
        if schedule_state.next_run_time:
            click.echo(f"Next run: {schedule_state.next_run_time}")
        if schedule_state.last_run_time:
            click.echo(f"Last run: {schedule_state.last_run_time}")
        
        # Daemon status
        daemon_running = schedule_state_manager.is_daemon_running()
        daemon_icon = "🟢" if daemon_running else "🔴"
        click.echo(f"Daemon: {daemon_icon} {'Running' if daemon_running else 'Stopped'}")
        
        if daemon_running:
            pid = schedule_state_manager.get_daemon_pid()
            if pid:
                click.echo(f"PID: {pid}")
        
    except Exception as e:
        click.echo(f"❌ Failed to show schedule: {e}", err=True)
        sys.exit(1)


@schedule.command()
@click.option('--next', default=5, help='Number of upcoming runs to show')
def list(next: int):
    """List schedule history and upcoming runs"""
    try:
        click.echo("📋 Schedule Information")
        click.echo("=" * 40)
        
        # Get recent backup runs
        recent_runs = state_manager.get_recent_runs(10)
        if recent_runs:
            click.echo(f"🕒 Recent Runs:")
            for run in recent_runs[:5]:
                status_icon = "✅" if run.status.value == "success" else "❌"
                duration_str = f"({run.duration:.1f}s)" if run.duration else ""
                click.echo(f"   {status_icon} {run.run_id}: {run.status.value} {duration_str}")
        
        # Show next scheduled runs if daemon is running
        schedule_state = schedule_state_manager.load_state()
        if schedule_state and schedule_state.enabled and schedule_state.cron:
            click.echo(f"\n📅 Upcoming Runs:")
            
            # Validate cron and get next times
            valid, error, next_times = ScheduleValidator.validate_cron(schedule_state.cron)
            if valid and next_times:
                for i, next_time in enumerate(next_times[:next], 1):
                    click.echo(f"   {i}. {next_time}")
            else:
                click.echo(f"   ❌ Invalid cron expression: {error}")
        else:
            click.echo(f"\n📅 No active schedule found")
        
    except Exception as e:
        click.echo(f"❌ Failed to list schedule: {e}", err=True)
        sys.exit(1)


@schedule.command()
@click.option('--cron', help='New cron expression')
@click.option('--timezone', help='New timezone')
@click.option('--persist', is_flag=True, help='Save changes to config file')
def set(cron: str, timezone: str, persist: bool):
    """Update schedule settings"""
    try:
        updates = {}
        
        # Validate cron if provided
        if cron:
            valid, error, next_times = ScheduleValidator.validate_cron(cron)
            if not valid:
                click.echo(f"❌ Invalid cron expression: {error}", err=True)
                sys.exit(1)
            
            updates['cron'] = cron
            click.echo(f"✅ Cron expression validated")
            click.echo("📅 Next 5 runs:")
            for i, next_time in enumerate(next_times[:5], 1):
                click.echo(f"   {i}. {next_time}")
        
        # Validate timezone if provided
        if timezone:
            valid, error, similar = ScheduleValidator.validate_timezone(timezone)
            if not valid:
                click.echo(f"❌ Invalid timezone: {error}", err=True)
                if similar:
                    click.echo("💡 Did you mean one of these?")
                    for tz in similar:
                        click.echo(f"   - {tz}")
                sys.exit(1)
            
            updates['timezone'] = timezone
            click.echo(f"✅ Timezone validated: {timezone}")
        
        if not updates:
            click.echo("❌ No changes specified", err=True)
            sys.exit(1)
        
        # Check if daemon is running
        daemon_running = schedule_state_manager.is_daemon_running()
        
        if daemon_running:
            # Send update to running daemon
            success = schedule_state_manager.write_update_request(updates)
            if success:
                # Send SIGHUP signal
                import os, signal
                pid = schedule_state_manager.get_daemon_pid()
                if pid:
                    os.kill(pid, signal.SIGHUP)
                    click.echo("🚀 Schedule update sent to daemon")
                else:
                    click.echo("⚠️  Could not signal daemon, but update file written")
            else:
                click.echo("❌ Failed to write update request", err=True)
                sys.exit(1)
        else:
            # Update state directly (daemon not running)
            schedule_state_manager.update_runtime_state(**updates)
            click.echo("✅ Schedule updated (daemon not running)")
        
        if persist:
            click.echo("💾 --persist flag noted, but config file update not yet implemented")
        
    except Exception as e:
        click.echo(f"❌ Failed to set schedule: {e}", err=True)
        sys.exit(1)


@schedule.command()
@click.option('--persist', is_flag=True, help='Save changes to config file')
def enable(persist: bool):
    """Enable scheduling"""
    try:
        # Same logic as set command but for enabled flag
        updates = {'enabled': True}
        
        daemon_running = schedule_state_manager.is_daemon_running()
        
        if daemon_running:
            success = schedule_state_manager.write_update_request(updates)
            if success:
                import os, signal
                pid = schedule_state_manager.get_daemon_pid()
                if pid:
                    os.kill(pid, signal.SIGHUP)
                    click.echo("✅ Scheduling enabled")
                else:
                    click.echo("⚠️  Update written, but could not signal daemon")
            else:
                click.echo("❌ Failed to enable scheduling", err=True)
                sys.exit(1)
        else:
            schedule_state_manager.update_runtime_state(**updates)
            click.echo("✅ Scheduling enabled (will take effect when daemon starts)")
        
        if persist:
            click.echo("💾 --persist flag noted, but config file update not yet implemented")
            
    except Exception as e:
        click.echo(f"❌ Failed to enable schedule: {e}", err=True)
        sys.exit(1)


@schedule.command()
@click.option('--persist', is_flag=True, help='Save changes to config file')
def disable(persist: bool):
    """Disable scheduling"""
    try:
        updates = {'enabled': False}
        
        daemon_running = schedule_state_manager.is_daemon_running()
        
        if daemon_running:
            success = schedule_state_manager.write_update_request(updates)
            if success:
                import os, signal
                pid = schedule_state_manager.get_daemon_pid()
                if pid:
                    os.kill(pid, signal.SIGHUP)
                    click.echo("✅ Scheduling disabled")
                else:
                    click.echo("⚠️  Update written, but could not signal daemon")
            else:
                click.echo("❌ Failed to disable scheduling", err=True)
                sys.exit(1)
        else:
            schedule_state_manager.update_runtime_state(**updates)
            click.echo("✅ Scheduling disabled")
        
        if persist:
            click.echo("💾 --persist flag noted, but config file update not yet implemented")
            
    except Exception as e:
        click.echo(f"❌ Failed to disable schedule: {e}", err=True)
        sys.exit(1)


@schedule.command()
@click.option('--cron', required=True, help='Cron expression to validate')
@click.option('--timezone', default='UTC', help='Timezone for validation')
def validate(cron: str, timezone: str):
    """Validate cron expression"""
    try:
        # Validate timezone first
        tz_valid, tz_error, tz_similar = ScheduleValidator.validate_timezone(timezone)
        if not tz_valid:
            click.echo(f"❌ Invalid timezone: {tz_error}", err=True)
            if tz_similar:
                click.echo("💡 Did you mean one of these?")
                for tz in tz_similar:
                    click.echo(f"   - {tz}")
            sys.exit(1)
        
        # Validate cron expression
        valid, error, next_times = ScheduleValidator.validate_cron(cron)
        
        if valid:
            click.echo(f"✅ Cron expression is valid: {cron}")
            click.echo(f"🌍 Timezone: {timezone}")
            click.echo("📅 Next 5 scheduled times:")
            
            import pytz
            tz = pytz.timezone(timezone)
            for i, next_time in enumerate(next_times[:5], 1):
                local_time = next_time.astimezone(tz)
                click.echo(f"   {i}. {local_time}")
        else:
            click.echo(f"❌ Invalid cron expression: {error}", err=True)
            sys.exit(1)
            
    except Exception as e:
        click.echo(f"❌ Validation failed: {e}", err=True)
        sys.exit(1)


@cli.group()
def database():
    """Database backup management commands"""
    pass


@database.command()
@click.option(
    '-c', '--config',
    type=click.Path(exists=True, path_type=Path),
    default=Path('config.yml'),
    help='Configuration file path (default: config.yml)'
)
@click.option(
    '--name',
    help='Test specific database by name (default: all)'
)
def test(config: Path, name: str):
    """Test database connections"""
    try:
        # Load configuration
        app_config = AppConfig.from_yaml(config)
        
        if not app_config.database.enabled:
            click.echo("❌ Database backup is disabled in configuration", err=True)
            sys.exit(1)
        
        if not app_config.database.items:
            click.echo("❌ No database items configured", err=True)
            sys.exit(1)
        
        # Validate all database configurations first
        validation_errors = app_config.database.validate_all_items()
        if validation_errors:
            click.echo("❌ Database configuration validation failed:", err=True)
            for db_name, errors in validation_errors.items():
                click.echo(f"   {db_name}:")
                for error in errors:
                    click.echo(f"     • {error}")
            sys.exit(1)
        
        # Filter databases if name specified
        databases_to_test = app_config.database.items
        if name:
            databases_to_test = [db for db in app_config.database.items if db.name == name]
            if not databases_to_test:
                click.echo(f"❌ Database '{name}' not found in configuration", err=True)
                sys.exit(1)
        
        click.echo(f"🔧 Testing database connections...")
        click.echo(f"📊 Found {len(databases_to_test)} database(s) to test\n")
        
        success_count = 0
        
        for db_item in databases_to_test:
            click.echo(f"🗄️ Testing {db_item.name} ({db_item.engine}):")
            
            try:
                # Create executor to test connection
                import tempfile
                with tempfile.TemporaryDirectory() as temp_dir:
                    executor = DatabaseDumpExecutor(
                        temp_dir=Path(temp_dir),
                        output_dir=Path(temp_dir),
                        run_id="test"
                    )
                    
                    # Test connection based on engine type
                    if db_item.engine == 'mysql':
                        result = executor._test_mysql_connection(db_item)
                    elif db_item.engine == 'postgres':
                        result = executor._test_postgres_connection(db_item)
                    elif db_item.engine == 'sqlite':
                        result = executor._test_sqlite_connection(db_item)
                    else:
                        result = {'success': False, 'message': f'Unsupported engine: {db_item.engine}'}
                    
                    if result['success']:
                        click.echo(f"   ✅ Connection successful!")
                        if 'version' in result:
                            click.echo(f"   📋 Version: {result['version']}")
                        if 'details' in result:
                            click.echo(f"   📝 Details: {result['details']}")
                        success_count += 1
                    else:
                        click.echo(f"   ❌ Connection failed: {result['message']}")
                        
            except Exception as e:
                click.echo(f"   ❌ Test failed: {e}")
            
            click.echo()  # Empty line between tests
        
        # Summary
        if success_count == len(databases_to_test):
            click.echo(f"🎉 All {len(databases_to_test)} database connection(s) successful!")
        else:
            failed_count = len(databases_to_test) - success_count
            click.echo(f"⚠️  {success_count}/{len(databases_to_test)} connections successful, {failed_count} failed")
            sys.exit(1)
            
    except FileNotFoundError as e:
        click.echo(f"❌ Error: {e}", err=True)
        sys.exit(1)
    except ValidationError as e:
        click.echo("❌ Configuration validation failed:", err=True)
        for error in e.errors():
            field = " -> ".join(str(x) for x in error['loc'])
            click.echo(f"   {field}: {error['msg']}", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"❌ Unexpected error: {e}", err=True)
        sys.exit(1)


@database.command()
@click.option(
    '-c', '--config',
    type=click.Path(exists=True, path_type=Path),
    default=Path('config.yml'),
    help='Configuration file path (default: config.yml)'
)
@click.option(
    '--name',
    help='Dump specific database by name (default: all)'
)
@click.option(
    '--output-dir',
    type=click.Path(path_type=Path),
    default=Path('db_dumps'),
    help='Output directory for database dumps (default: db_dumps)'
)
@click.option(
    '--dry-run',
    is_flag=True,
    help='Show what would be dumped without actually doing it'
)
def dump(config: Path, name: str, output_dir: Path, dry_run: bool):
    """Create database dumps"""
    try:
        # Load configuration
        app_config = AppConfig.from_yaml(config)
        
        if not app_config.database.enabled:
            click.echo("❌ Database backup is disabled in configuration", err=True)
            sys.exit(1)
        
        if not app_config.database.items:
            click.echo("❌ No database items configured", err=True)
            sys.exit(1)
        
        # Validate all database configurations first
        validation_errors = app_config.database.validate_all_items()
        if validation_errors:
            click.echo("❌ Database configuration validation failed:", err=True)
            for db_name, errors in validation_errors.items():
                click.echo(f"   {db_name}:")
                for error in errors:
                    click.echo(f"     • {error}")
            sys.exit(1)
        
        # Filter databases if name specified
        databases_to_dump = app_config.database.items
        if name:
            databases_to_dump = [db for db in app_config.database.items if db.name == name]
            if not databases_to_dump:
                click.echo(f"❌ Database '{name}' not found in configuration", err=True)
                sys.exit(1)
        
        if dry_run:
            click.echo(f"🔍 DRY RUN - Database dump preview")
            click.echo(f"📁 Output directory: {output_dir.absolute()}")
            click.echo(f"📊 Found {len(databases_to_dump)} database(s) to dump:\n")
            
            for db_item in databases_to_dump:
                click.echo(f"🗄️ {db_item.name} ({db_item.engine}):")
                if db_item.engine == 'sqlite':
                    click.echo(f"   📁 Source: {db_item.path}")
                else:
                    click.echo(f"   🔗 Host: {db_item.host}:{db_item.port}")
                    click.echo(f"   🗃️ Database: {db_item.database}")
                
                click.echo(f"   ⚙️  Compress: {'Yes' if db_item.compress else 'No'}")
                click.echo(f"   ⏱️  Timeout: {db_item.timeout_sec}s")
                
                if db_item.ignore_tables:
                    click.echo(f"   🚫 Ignore tables: {', '.join(db_item.ignore_tables)}")
                click.echo()
            
            click.echo("🔍 DRY RUN - No actual dumps were created")
            return
        
        # Create output directory
        output_dir.mkdir(parents=True, exist_ok=True)
        
        click.echo(f"🚀 Starting database dump operation...")
        click.echo(f"📁 Output directory: {output_dir.absolute()}")
        click.echo(f"📊 Found {len(databases_to_dump)} database(s) to dump\n")
        
        success_count = 0
        
        try:
            import tempfile
            from datetime import datetime
            
            with tempfile.TemporaryDirectory() as temp_dir:
                # Create executor
                executor = DatabaseDumpExecutor(
                    temp_dir=Path(temp_dir),
                    output_dir=output_dir,
                    run_id=f"cli_dump_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
                )
                
                # Execute dumps
                results = executor.backup_all_databases(databases_to_dump)
                
                for result in results:
                    click.echo(f"🗄️ {result.database_name} ({result.database_engine}):")
                    
                    if result.success:
                        click.echo(f"   ✅ Dump successful!")
                        if result.output_path:
                            click.echo(f"   📁 Output: {result.output_path}")
                            click.echo(f"   📏 Size: {result.size_mb}MB")
                        click.echo(f"   ⏱️  Duration: {result.duration_seconds}s")
                        success_count += 1
                    else:
                        click.echo(f"   ❌ Dump failed: {result.error_message}")
                    
                    click.echo()  # Empty line between results
                
        except Exception as e:
            click.echo(f"❌ Dump operation failed: {e}", err=True)
            sys.exit(1)
        
        # Summary
        if success_count == len(databases_to_dump):
            click.echo(f"🎉 All {len(databases_to_dump)} database dump(s) completed successfully!")
        else:
            failed_count = len(databases_to_dump) - success_count
            click.echo(f"⚠️  {success_count}/{len(databases_to_dump)} dumps successful, {failed_count} failed")
            sys.exit(1)
            
    except FileNotFoundError as e:
        click.echo(f"❌ Error: {e}", err=True)
        sys.exit(1)
    except ValidationError as e:
        click.echo("❌ Configuration validation failed:", err=True)
        for error in e.errors():
            field = " -> ".join(str(x) for x in error['loc'])
            click.echo(f"   {field}: {error['msg']}", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"❌ Unexpected error: {e}", err=True)
        sys.exit(1)


@database.command()
@click.option(
    '-c', '--config',
    type=click.Path(exists=True, path_type=Path),
    default=Path('config.yml'),
    help='Configuration file path (default: config.yml)'
)
def validate(config: Path):
    """Validate database configuration"""
    try:
        # Load configuration
        app_config = AppConfig.from_yaml(config)
        
        click.echo("🔧 Validating database configuration...")
        
        if not app_config.database.enabled:
            click.echo("⚠️  Database backup is disabled")
            click.echo("   Enable it with: database.enabled = true")
            return
        
        if not app_config.database.items:
            click.echo("❌ No database items configured")
            sys.exit(1)
        
        # Perform validation
        validation_errors = app_config.database.validate_all_items()
        
        if validation_errors:
            click.echo("❌ Database configuration validation failed:")
            for db_name, errors in validation_errors.items():
                click.echo(f"   🗄️ {db_name}:")
                for error in errors:
                    click.echo(f"     • {error}")
            sys.exit(1)
        else:
            click.echo("✅ Database configuration is valid!")
            click.echo(f"📊 Found {len(app_config.database.items)} database(s):")
            
            for db_item in app_config.database.items:
                click.echo(f"   🗄️ {db_item.name} ({db_item.engine})")
                if db_item.engine == 'sqlite':
                    click.echo(f"      📁 Path: {db_item.path}")
                else:
                    click.echo(f"      🔗 Host: {db_item.host}:{db_item.port}")
                    click.echo(f"      🗃️ Database: {db_item.database}")
                    click.echo(f"      👤 User: {db_item.user}")
                    
                    # Check environment variable
                    import os
                    if db_item.password_env and os.getenv(db_item.password_env):
                        click.echo(f"      🔑 Password: ✅ Environment variable set")
                    else:
                        click.echo(f"      🔑 Password: ❌ Environment variable not set")
            
    except FileNotFoundError as e:
        click.echo(f"❌ Error: {e}", err=True)
        sys.exit(1)
    except ValidationError as e:
        click.echo("❌ Configuration validation failed:", err=True)
        for error in e.errors():
            field = " -> ".join(str(x) for x in error['loc'])
            click.echo(f"   {field}: {error['msg']}", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"❌ Unexpected error: {e}", err=True)
        sys.exit(1)


def _setup_logging(log_level: str = "INFO"):
    """设置日志"""
    level = getattr(logging, log_level.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )


def main():
    """Main entry point"""
    cli()


if __name__ == '__main__':
    main()