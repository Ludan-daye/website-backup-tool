#!/bin/bash
set -euo pipefail

# Website Backup Docker Setup Script
# Prepares the environment for containerized deployment

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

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

echo "=============================================="
echo "  Website Backup Docker Environment Setup"
echo "=============================================="

# Get the script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

log_info "Setting up Docker environment in: $PROJECT_DIR"

# Create required directories if they don't exist
log_info "Creating/verifying data directories..."

REQUIRED_DIRS=(
    "backups"
    "runs" 
    "logs"
    "config"
)

for dir in "${REQUIRED_DIRS[@]}"; do
    if [[ ! -d "$dir" ]]; then
        mkdir -p "$dir"
        log_info "Created directory: $dir"
    else
        log_info "Directory exists: $dir"
    fi
    
    # Ensure proper permissions (readable by all, writable by owner)
    chmod 755 "$dir"
done

# Create .env file if it doesn't exist
if [[ ! -f ".env" ]]; then
    log_info "Creating .env file from template..."
    cp docker/env.example .env
    
    log_warning "IMPORTANT: Please edit .env file and configure the following:"
    log_warning "  1. X_ADMIN_TOKEN - Set a strong admin token"
    log_warning "  2. GITHUB_TOKEN - Set your GitHub Personal Access Token (if needed)"
    log_warning "  3. TZ - Adjust timezone if needed"
    log_warning "  4. ALLOWED_ORIGINS - Configure CORS for your domain"
    
    echo ""
    echo "Example commands to edit .env:"
    echo "  nano .env"
    echo "  vim .env" 
    echo "  code .env"
    echo ""
else
    log_info ".env file already exists"
    
    # Check for placeholder values
    if grep -q "your-admin-secret-token-change-this" .env; then
        log_error "X_ADMIN_TOKEN still has placeholder value!"
        log_error "Please edit .env and set a secure admin token"
    fi
    
    if grep -q "your-github-personal-access-token" .env; then
        log_warning "GITHUB_TOKEN has placeholder value - edit .env if you need GitHub integration"
    fi
fi

# Check Docker availability
log_info "Checking Docker installation..."

if ! command -v docker &> /dev/null; then
    log_error "Docker is not installed or not in PATH"
    log_error "Please install Docker: https://docs.docker.com/get-docker/"
    exit 1
fi

if ! command -v docker compose &> /dev/null && ! command -v docker-compose &> /dev/null; then
    log_error "Docker Compose is not installed or not in PATH"
    log_error "Please install Docker Compose: https://docs.docker.com/compose/install/"
    exit 1
fi

# Test Docker daemon
if ! docker info &> /dev/null; then
    log_error "Docker daemon is not running"
    log_error "Please start Docker daemon first"
    exit 1
fi

log_success "Docker is properly installed and running"

# Make scripts executable
log_info "Setting executable permissions on scripts..."
chmod +x docker/entrypoint.api.sh
chmod +x docker/healthcheck.api.sh
chmod +x docker/setup.sh

# Display next steps
echo ""
log_success "Setup completed successfully!"
echo ""
echo "Next steps:"
echo "  1. Edit .env file with your configuration"
echo "  2. Build and start services: docker compose up -d"
echo "  3. Check logs: docker compose logs -f"
echo "  4. Access web interface: http://localhost:\${WEB_PORT:-8080}"
echo "  5. Access API docs: http://localhost:\${API_PORT:-8000}/docs"
echo ""
echo "Useful commands:"
echo "  - View running services: docker compose ps"
echo "  - Stop services: docker compose down"
echo "  - Rebuild services: docker compose build"
echo "  - View logs: docker compose logs [service_name]"
echo ""

log_info "Setup script completed!"