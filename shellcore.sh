#!/bin/bash
#
# ShellCore CLI Tool
# Simple command-line interface for managing ShellCore
#

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

# Print banner
print_banner() {
    echo -e "${CYAN}"
    echo "    🐚 ShellCore CLI"
    echo -e "${NC}"
}

# Show help
show_help() {
    echo "Usage: ./shellcore.sh [command]"
    echo ""
    echo "Commands:"
    echo "  start       Start ShellCore"
    echo "  stop        Stop ShellCore"
    echo "  restart     Restart ShellCore"
    echo "  status      Show system status"
    echo "  logs        View logs"
    echo "  setup       Run setup wizard"
    echo "  update      Update to latest version"
    echo "  backup      Backup data"
    echo "  config      Edit configuration"
    echo "  test        Test API connectivity"
    echo "  doctor      Diagnose issues"
    echo ""
    echo "Examples:"
    echo "  ./shellcore.sh start      # Start ShellCore"
    echo "  ./shellcore.sh logs       # View logs"
    echo "  ./shellcore.sh status     # Check status"
}

# Start ShellCore
cmd_start() {
    echo -e "${BLUE}🚀 Starting ShellCore...${NC}"
    
    # Check if already running
    if docker compose ps | grep -q "Up"; then
        echo -e "${YELLOW}⚠ ShellCore is already running${NC}"
        echo ""
        cmd_status
        return
    fi
    
    # Check if config exists
    if [ ! -f ".env" ] || [ ! -f "config.yaml" ]; then
        echo -e "${RED}❌ Configuration not found${NC}"
        echo ""
        echo "Please run setup first:"
        echo "  ./shellcore.sh setup"
        exit 1
    fi
    
    docker compose up -d
    
    echo ""
    echo -e "${GREEN}✅ ShellCore started!${NC}"
    echo ""
    echo "  Web UI:   http://localhost:8000"
    echo "  API Docs: http://localhost:8000/docs"
    echo ""
    
    # Wait for health check
    echo -n "Waiting for health check..."
    for i in {1..30}; do
        if curl -s http://localhost:8000/api/health >/dev/null 2>&1; then
            echo -e " ${GREEN}OK${NC}"
            return
        fi
        sleep 1
        echo -n "."
    done
    echo -e " ${YELLOW}Timeout${NC}"
    echo "Check logs with: ./shellcore.sh logs"
}

# Stop ShellCore
cmd_stop() {
    echo -e "${BLUE}🛑 Stopping ShellCore...${NC}"
    docker compose down
    echo -e "${GREEN}✅ ShellCore stopped${NC}"
}

# Restart ShellCore
cmd_restart() {
    cmd_stop
    echo ""
    cmd_start
}

# Show status
cmd_status() {
    echo -e "${BLUE}📊 ShellCore Status${NC}"
    echo ""
    
    # Container status
    echo "Containers:"
    docker compose ps 2>/dev/null || echo "  Not running"
    
    echo ""
    
    # Health check
    echo "Health Check:"
    if curl -s http://localhost:8000/api/health >/dev/null 2>&1; then
        echo -e "  ${GREEN}✓${NC} API is responding"
        
        # Get detailed status
        local status=$(curl -s http://localhost:8000/api/status 2>/dev/null)
        if [ -n "$status" ]; then
            echo ""
            echo "System Info:"
            echo "$status" | python3 -c "
import sys, json
data = json.load(sys.stdin)
print(f\"  Profile: {data.get('profile', 'unknown').upper()}\")
print(f\"  Memory: {data.get('memory', {}).get('used_mb', 0):.0f} MB / {data.get('memory', {}).get('total_mb', 0):.0f} MB\")
print(f\"  CPU: {data.get('cpu', {}).get('percent', 0):.1f}%\")
" 2>/dev/null || true
        fi
    else
        echo -e "  ${RED}✗${NC} API not responding"
        echo "  Is ShellCore running? Try: ./shellcore.sh start"
    fi
}

# View logs
cmd_logs() {
    echo -e "${BLUE}📜 Logs (Press Ctrl+C to exit)${NC}"
    echo ""
    docker compose logs -f
}

# Run setup
cmd_setup() {
    ./setup.sh
}

# Update
cmd_update() {
    echo -e "${BLUE}⬇️  Updating ShellCore...${NC}"
    
    # Backup first
    cmd_backup
    
    # Pull latest
    git pull origin main
    
    # Rebuild and restart
    docker compose down
    docker compose pull
    docker compose up -d --build
    
    echo ""
    echo -e "${GREEN}✅ Update complete!${NC}"
}

# Backup
cmd_backup() {
    echo -e "${BLUE}💾 Creating backup...${NC}"
    
    mkdir -p backups
    local backup_file="backups/shellcore-backup-$(date +%Y%m%d-%H%M%S).tar.gz"
    
    tar -czf "$backup_file" data/ config.yaml .env 2>/dev/null || true
    
    echo -e "${GREEN}✅ Backup created: $backup_file${NC}"
}

# Edit config
cmd_config() {
    echo "Edit configuration:"
    echo ""
    echo "  1) Edit .env (API keys)"
    echo "  2) Edit config.yaml (advanced settings)"
    echo ""
    echo -n "Choice [1-2]: "
    read choice
    
    case $choice in
        1)
            ${EDITOR:-nano} .env
            ;;
        2)
            ${EDITOR:-nano} config.yaml
            ;;
        *)
            echo "Invalid choice"
            ;;
    esac
}

# Test API
cmd_test() {
    echo -e "${BLUE}🧪 Testing API...${NC}"
    echo ""
    
    # Health check
    echo -n "Health check: "
    if curl -s http://localhost:8000/api/health >/dev/null 2>&1; then
        echo -e "${GREEN}✓ OK${NC}"
    else
        echo -e "${RED}✗ Failed${NC}"
    fi
    
    # Status
    echo -n "Status endpoint: "
    if curl -s http://localhost:8000/api/status >/dev/null 2>&1; then
        echo -e "${GREEN}✓ OK${NC}"
    else
        echo -e "${RED}✗ Failed${NC}"
    fi
    
    # Hardware
    echo -n "Hardware endpoint: "
    if curl -s http://localhost:8000/api/hardware >/dev/null 2>&1; then
        echo -e "${GREEN}✓ OK${NC}"
    else
        echo -e "${RED}✗ Failed${NC}"
    fi
}

# Doctor - diagnose issues
cmd_doctor() {
    echo -e "${BLUE}🔍 ShellCore Doctor${NC}"
    echo ""
    
    local issues=0
    
    # Check Docker
    echo -n "Docker installed: "
    if command -v docker >/dev/null 2>&1; then
        echo -e "${GREEN}✓${NC}"
    else
        echo -e "${RED}✗${NC}"
        ((issues++))
    fi
    
    # Check Docker Compose
    echo -n "Docker Compose: "
    if docker compose version >/dev/null 2>&1 || docker-compose version >/dev/null 2>&1; then
        echo -e "${GREEN}✓${NC}"
    else
        echo -e "${RED}✗${NC}"
        ((issues++))
    fi
    
    # Check config files
    echo -n ".env file: "
    if [ -f ".env" ]; then
        echo -e "${GREEN}✓${NC}"
    else
        echo -e "${RED}✗ Missing${NC}"
        ((issues++))
    fi
    
    echo -n "config.yaml: "
    if [ -f "config.yaml" ]; then
        echo -e "${GREEN}✓${NC}"
    else
        echo -e "${RED}✗ Missing${NC}"
        ((issues++))
    fi
    
    # Check API key
    echo -n "OpenAI API key: "
    if grep -q "OPENAI_API_KEY=sk-" .env 2>/dev/null; then
        echo -e "${GREEN}✓${NC}"
    else
        echo -e "${RED}✗ Not configured${NC}"
        ((issues++))
    fi
    
    # Check if running
    echo -n "ShellCore running: "
    if docker compose ps | grep -q "Up" 2>/dev/null; then
        echo -e "${GREEN}✓${NC}"
    else
        echo -e "${YELLOW}⚠ Not running${NC}"
    fi
    
    echo ""
    if [ $issues -eq 0 ]; then
        echo -e "${GREEN}✅ All checks passed!${NC}"
    else
        echo -e "${YELLOW}⚠ Found $issues issue(s)${NC}"
        echo "Run: ./shellcore.sh setup"
    fi
}

# Main
main() {
    case "${1:-}" in
        start)
            cmd_start
            ;;
        stop)
            cmd_stop
            ;;
        restart)
            cmd_restart
            ;;
        status)
            cmd_status
            ;;
        logs)
            cmd_logs
            ;;
        setup)
            cmd_setup
            ;;
        update)
            cmd_update
            ;;
        backup)
            cmd_backup
            ;;
        config)
            cmd_config
            ;;
        test)
            cmd_test
            ;;
        doctor)
            cmd_doctor
            ;;
        help|--help|-h)
            print_banner
            show_help
            ;;
        *)
            print_banner
            show_help
            exit 1
            ;;
    esac
}

main "$@"
