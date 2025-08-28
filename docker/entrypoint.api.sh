#!/bin/bash
set -euo pipefail

# Website Backup API Container Entrypoint
# Performs startup validation and configuration before launching the API server

# Colors for output formatting
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Print startup banner
echo "==============================================="
echo "    Website Backup API Container Startup"
echo "==============================================="

# Print environment overview (sanitized)
log_info "Container Environment:"
log_info "  - Python: $(python --version)"
log_info "  - Timezone: ${TZ:-UTC}"
log_info "  - API Port: ${API_PORT:-8000}"
log_info "  - Log Level: ${LOG_LEVEL:-INFO}"
log_info "  - Workers: ${WORKERS:-auto}"

# Validate required environment variables
log_info "Validating environment configuration..."

# Check X_ADMIN_TOKEN
if [[ -z "${X_ADMIN_TOKEN:-}" ]]; then
    log_error "X_ADMIN_TOKEN environment variable is required but not set"
    log_error "Please set X_ADMIN_TOKEN in your .env file"
    exit 1
fi

# Validate token is not default/weak
if [[ "${X_ADMIN_TOKEN}" == "your-admin-secret-token-change-this" ]] || [[ "${X_ADMIN_TOKEN}" == "admin-secret-token" ]]; then
    log_error "X_ADMIN_TOKEN is set to a default/example value"
    log_error "Please set a strong, unique token in your .env file"
    exit 1
fi

if [[ ${#X_ADMIN_TOKEN} -lt 16 ]]; then
    log_warning "X_ADMIN_TOKEN is shorter than 16 characters, consider using a longer token"
fi

log_success "X_ADMIN_TOKEN validation passed"

# Validate GITHUB_TOKEN if set
if [[ -n "${GITHUB_TOKEN:-}" ]]; then
    if [[ "${GITHUB_TOKEN}" == "your-github-personal-access-token" ]]; then
        log_warning "GITHUB_TOKEN appears to be a placeholder value"
    else
        log_success "GITHUB_TOKEN is configured"
    fi
fi

# Validate and create required directories
log_info "Setting up data directories..."

# Create directories with proper permissions
mkdir -p /data/backups /data/runs /data/logs
chmod 755 /data/backups /data/runs /data/logs

# Check if config file exists and validate it
if [[ -f "/app/config/config.yml" ]]; then
    log_info "Configuration file detected, validating..."
    
    # Basic YAML syntax check
    if python -c "import yaml; yaml.safe_load(open('/app/config/config.yml'))" 2>/dev/null; then
        log_success "Configuration file syntax is valid"
    else
        log_error "Configuration file has invalid YAML syntax"
        exit 1
    fi
else
    log_info "No configuration file found - API will run in setup mode"
fi

# Set timezone if specified
if [[ -n "${TZ:-}" ]]; then
    log_info "Setting timezone to ${TZ}"
    export TZ="${TZ}"
fi

# Check API health endpoint availability (wait for potential migrations/setup)
log_info "Preparing to start API server..."

# Set default values for uvicorn
export PYTHONPATH="${PYTHONPATH:-/app}"
export PYTHONUNBUFFERED="${PYTHONUNBUFFERED:-1}"

# Determine worker count
WORKER_COUNT="${WORKERS:-1}"
if [[ "${WORKER_COUNT}" == "auto" ]]; then
    WORKER_COUNT=$(nproc)
fi

log_success "Startup validation completed successfully"
log_info "Starting API server with ${WORKER_COUNT} worker(s)..."

# Execute the main command
# Convert LOG_LEVEL to lowercase for uvicorn
LOG_LEVEL_LOWER=$(echo "${LOG_LEVEL:-info}" | tr '[:upper:]' '[:lower:]')

exec python -m uvicorn src.website_backup.api:app \
    --host 0.0.0.0 \
    --port "${API_PORT:-8000}" \
    --workers "${WORKER_COUNT}" \
    --log-level "${LOG_LEVEL_LOWER}" \
    --access-log \
    --no-use-colors