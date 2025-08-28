#!/bin/bash
set -euo pipefail

# Website Backup API Health Check Script
# Validates that the API server is healthy and responding correctly

# Configuration
API_PORT="${API_PORT:-8000}"
HEALTH_ENDPOINT="http://localhost:${API_PORT}/api/health"
TIMEOUT=10
MAX_RETRIES=3

# Logging function
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] HEALTHCHECK: $1"
}

# Perform health check with retries
for attempt in $(seq 1 $MAX_RETRIES); do
    log "Attempt $attempt/$MAX_RETRIES: Checking $HEALTH_ENDPOINT"
    
    # Use curl to check the health endpoint
    if curl -sf --max-time "$TIMEOUT" "$HEALTH_ENDPOINT" > /dev/null 2>&1; then
        log "✓ Health check passed - API is responding"
        
        # Optional: Additional validation of response content
        RESPONSE=$(curl -sf --max-time "$TIMEOUT" "$HEALTH_ENDPOINT" 2>/dev/null || echo "")
        if echo "$RESPONSE" | grep -q '"status"'; then
            log "✓ Response contains expected status field"
            exit 0
        else
            log "⚠ Response received but format unexpected: $RESPONSE"
            # Still consider it healthy if we get a response
            exit 0
        fi
    else
        log "✗ Health check failed (attempt $attempt/$MAX_RETRIES)"
        
        # If this isn't the last attempt, wait before retrying
        if [[ $attempt -lt $MAX_RETRIES ]]; then
            sleep 2
        fi
    fi
done

log "✗ All health check attempts failed - marking container unhealthy"
exit 1