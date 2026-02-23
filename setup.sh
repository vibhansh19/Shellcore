#!/bin/bash
#
# ShellCore Interactive Setup Script
# One-command setup with GUI wizard
#

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
MAGENTA='\033[0;35m'
NC='\033[0m' # No Color
BOLD='\033[1m'

# Get script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Print banner
print_banner() {
    clear
    echo -e "${CYAN}"
    echo "    🐚 ==========================================="
    echo "    │                                           │"
    echo "    │   ${BOLD}ShellCore${NC}${CYAN} - AI Agent Platform          │"
    echo "    │                                           │"
    echo "    │   Your AI. Your Rules. Zero Complexity.   │"
    echo "    │   Any Hardware.                           │"
    echo "    │                                           │"
    echo "    ===========================================${NC}"
    echo ""
}

# Check prerequisites
check_prerequisites() {
    echo -e "${BLUE}🔍 Checking prerequisites...${NC}"
    echo ""
    
    local all_good=true
    
    # Check Docker
    if command -v docker &> /dev/null; then
        local docker_version=$(docker --version | cut -d ' ' -f3 | tr -d ',')
        echo -e "  ${GREEN}✓${NC} Docker installed: $docker_version"
    else
        echo -e "  ${RED}✗${NC} Docker not installed"
        echo -e "     ${YELLOW}→ Install from: https://docs.docker.com/get-docker/${NC}"
        all_good=false
    fi
    
    # Check Docker Compose
    if docker compose version &> /dev/null 2>&1 || docker-compose version &> /dev/null 2>&1; then
        echo -e "  ${GREEN}✓${NC} Docker Compose installed"
    else
        echo -e "  ${RED}✗${NC} Docker Compose not installed"
        echo -e "     ${YELLOW}→ Install from: https://docs.docker.com/compose/install/${NC}"
        all_good=false
    fi
    
    # Check Git
    if command -v git &> /dev/null; then
        echo -e "  ${GREEN}✓${NC} Git installed"
    else
        echo -e "  ${YELLOW}⚠ Git not installed (optional)${NC}"
    fi
    
    echo ""
    
    if [ "$all_good" = false ]; then
        echo -e "${RED}❌ Please install missing prerequisites and run again.${NC}"
        exit 1
    fi
    
    echo -e "${GREEN}✓ All prerequisites met!${NC}"
    echo ""
}

# Detect hardware
detect_hardware() {
    echo -e "${BLUE}📊 Detecting hardware...${NC}"
    echo ""
    
    # Try using Python if available
    if command -v python3 &> /dev/null; then
        python3 -c "
import psutil
import platform

mem = psutil.virtual_memory()
cpu_count = psutil.cpu_count()
cpu_freq = psutil.cpu_freq()
arch = platform.machine()
is_arm = 'arm' in arch.lower() or 'aarch' in arch.lower()

print(f'  Total RAM:     {mem.total / 1024 / 1024 / 1024:.1f} GB')
print(f'  Available RAM: {mem.available / 1024 / 1024:.1f} MB')
print(f'  CPU Cores:     {cpu_count}')
if cpu_freq:
    print(f'  CPU Frequency: {cpu_freq.current:.0f} MHz')
print(f'  Architecture:  {arch}')
print(f'  Platform:      {platform.system()}')
print(f'  ARM Device:    {\"Yes\" if is_arm else \"No\"}')

# Recommend profile
avail_mb = mem.available / 1024 / 1024
if avail_mb < 768:
    profile = 'NANO'
elif avail_mb < 1800:
    profile = 'LITE'
else:
    profile = 'FULL'

print(f'')
print(f'  Recommended Profile: {profile}')
" 2>/dev/null || echo "  (Python psutil not available for detailed detection)"
    else
        echo "  (Python not available for hardware detection)"
    fi
    
    echo ""
}

# Interactive prompt for API keys
prompt_api_keys() {
    echo -e "${BLUE}🔑 API Key Configuration${NC}"
    echo -e "${YELLOW}Press Enter to skip optional fields${NC}"
    echo ""
    
    # OpenAI API Key (Required)
    while true; do
        echo -ne "${BOLD}OpenAI API Key${NC} (required): "
        read -s OPENAI_KEY
        echo ""
        
        if [ -z "$OPENAI_KEY" ]; then
            echo -e "${RED}❌ OpenAI API Key is required${NC}"
            echo -e "${YELLOW}Get your key from: https://platform.openai.com/api-keys${NC}"
            echo ""
        else
            break
        fi
    done
    
    # OpenAI Model
    echo ""
    echo -e "${CYAN}Select OpenAI Model:${NC}"
    echo "  1) GPT-4o Mini (Fast & Cheap) ← Recommended"
    echo "  2) GPT-4o (Most Capable)"
    echo "  3) GPT-3.5 Turbo (Legacy)"
    echo ""
    echo -ne "Choice [1-3, default: 1]: "
    read MODEL_CHOICE
    
    case $MODEL_CHOICE in
        2) OPENAI_MODEL="gpt-4o" ;;
        3) OPENAI_MODEL="gpt-3.5-turbo" ;;
        *) OPENAI_MODEL="gpt-4o-mini" ;;
    esac
    
    echo -e "  Selected: ${GREEN}$OPENAI_MODEL${NC}"
    echo ""
    
    # Telegram (Optional)
    echo -ne "${BOLD}Telegram Bot Token${NC} (optional, get from @BotFather): "
    read TELEGRAM_TOKEN
    
    # Discord (Optional)
    echo ""
    echo -ne "${BOLD}Discord Bot Token${NC} (optional): "
    read DISCORD_TOKEN
    
    echo ""
}

# Select profile
select_profile() {
    echo -e "${BLUE}⚙️  Profile Selection${NC}"
    echo ""
    echo "ShellCore has three resource profiles:"
    echo ""
    echo -e "  ${GREEN}NANO${NC}  - 256-512MB RAM (Raspberry Pi, 512MB VPS)"
    echo "           ~70MB RAM usage"
    echo ""
    echo -e "  ${YELLOW}LITE${NC}  - 512MB-1.5GB RAM (1GB VPS, old laptop)"
    echo "           ~128MB RAM usage (without WhatsApp)"
    echo ""
    echo -e "  ${MAGENTA}FULL${NC}  - 2GB+ RAM (Modern hardware)"
    echo "           ~573MB RAM usage"
    echo ""
    echo -e "  ${CYAN}AUTO${NC}  - Auto-detect based on available RAM ← Recommended"
    echo ""
    echo -ne "Select profile [nano/lite/full/auto, default: auto]: "
    read PROFILE_CHOICE
    
    PROFILE_CHOICE=${PROFILE_CHOICE:-auto}
    PROFILE_CHOICE=$(echo "$PROFILE_CHOICE" | tr '[:upper:]' '[:lower:]')
    
    case $PROFILE_CHOICE in
        nano|n) 
            PROFILE="nano"
            echo -e "  Selected: ${GREEN}NANO${NC}"
            ;;
        lite|l) 
            PROFILE="lite"
            echo -e "  Selected: ${YELLOW}LITE${NC}"
            ;;
        full|f) 
            PROFILE="full"
            echo -e "  Selected: ${MAGENTA}FULL${NC}"
            ;;
        auto|a|"") 
            PROFILE="auto"
            echo -e "  Selected: ${CYAN}AUTO${NC} (will auto-detect on startup)"
            ;;
        *)
            PROFILE="auto"
            echo -e "  Invalid choice, using: ${CYAN}AUTO${NC}"
            ;;
    esac
    
    echo ""
}

# Create .env file
create_env_file() {
    echo -e "${BLUE}📝 Creating configuration files...${NC}"
    echo ""
    
    # Create .env
    cat > .env << EOF
# ShellCore Configuration - Auto-generated
# Generated on: $(date -Iseconds)

# =============================================================================
# Profile: nano | lite | full | auto
# =============================================================================
PROFILE=$PROFILE

# =============================================================================
# OpenAI Configuration (Required)
# =============================================================================
OPENAI_API_KEY=$OPENAI_KEY
OPENAI_MODEL=$OPENAI_MODEL

# =============================================================================
# Channel Bot Tokens (Optional)
# =============================================================================
EOF

    if [ -n "$TELEGRAM_TOKEN" ]; then
        echo "TELEGRAM_BOT_TOKEN=$TELEGRAM_TOKEN" >> .env
    else
        echo "# TELEGRAM_BOT_TOKEN=" >> .env
    fi
    
    if [ -n "$DISCORD_TOKEN" ]; then
        echo "DISCORD_BOT_TOKEN=$DISCORD_TOKEN" >> .env
    else
        echo "# DISCORD_BOT_TOKEN=" >> .env
    fi
    
    # Add optional settings
    cat >> .env << EOF

# =============================================================================
# Optional Settings (for FULL profile)
# =============================================================================
# POSTGRES_PASSWORD=changeme
# GRAFANA_PASSWORD=admin
EOF

    echo -e "  ${GREEN}✓${NC} Created ${BOLD}.env${NC}"
}

# Create config.yaml
create_config_file() {
    # Determine channels config
    TELEGRAM_ENABLED="false"
    DISCORD_ENABLED="false"
    
    if [ -n "$TELEGRAM_TOKEN" ]; then
        TELEGRAM_ENABLED="true"
    fi
    
    if [ -n "$DISCORD_TOKEN" ]; then
        DISCORD_ENABLED="true"
    fi
    
    cat > config.yaml << EOF
# ShellCore Configuration - Auto-generated
# Generated on: $(date -Iseconds)

# Profile Selection: nano | lite | full | auto
profile: $PROFILE

# Agent Configuration
agent:
  name: "ShellCore"
  description: "Your AI. Your Rules. Zero Complexity. Any Hardware."
  
  llm:
    provider: openai
    model: $OPENAI_MODEL
    api_key: \${OPENAI_API_KEY}
    max_tokens: 8192
    temperature: 0.7
    streaming: true
    context_window: 8192

# Channel Adapters
channels:
  telegram:
    enabled: $TELEGRAM_ENABLED
    bot_token: \${TELEGRAM_BOT_TOKEN}
  
  discord:
    enabled: $DISCORD_ENABLED
    bot_token: \${DISCORD_BOT_TOKEN}
  
  whatsapp:
    enabled: false
  
  webchat:
    enabled: true
    port: 8000

# Memory Configuration
memory:
  backend: auto
  sqlite_path: ./data/shellcore.db
  wal_mode: true
  vector_dimensions: 384
  similarity_threshold: 0.75

# Plugin System
plugins:
  enabled: true
  directory: ./plugins
  sandbox:
    type: auto

# Security
security:
  vault:
    enabled: true
    encryption: AES-256-GCM
    key_path: ./data/vault.key
  audit:
    enabled: true
    retention_days: 30
    audit_path: ./data/audit.db

# Performance Tuning
performance:
  lazy_imports: true
  message_batch_window_ms: 500

# Logging
logging:
  level: INFO
  file: ./data/shellcore.log
EOF

    echo -e "  ${GREEN}✓${NC} Created ${BOLD}config.yaml${NC}"
}

# Create data directory
setup_directories() {
    mkdir -p data
    mkdir -p plugins
    echo -e "  ${GREEN}✓${NC} Created data directories"
    echo ""
}

# Start web setup wizard
start_web_wizard() {
    echo -e "${BLUE}🌐 Starting Web Setup Wizard...${NC}"
    echo ""
    
    # Check if Python is available for simple HTTP server
    if command -v python3 &> /dev/null; then
        echo -e "${CYAN}Opening web setup wizard at: http://localhost:8080${NC}"
        echo -e "${YELLOW}Press Ctrl+C when done to continue...${NC}"
        echo ""
        
        cd setup && python3 -m http.server 8080 2>/dev/null || true
        cd ..
    else
        echo -e "${YELLOW}Python not available. Using CLI setup instead.${NC}"
        echo ""
    fi
}

# Print final instructions
print_final_instructions() {
    print_banner
    
    echo -e "${GREEN}✅ Setup Complete!${NC}"
    echo ""
    echo -e "${BOLD}Your configuration:${NC}"
    echo -e "  Profile: ${CYAN}$PROFILE${NC}"
    echo -e "  Model: ${CYAN}$OPENAI_MODEL${NC}"
    if [ -n "$TELEGRAM_TOKEN" ]; then
        echo -e "  Telegram: ${GREEN}Enabled${NC}"
    else
        echo -e "  Telegram: ${YELLOW}Disabled${NC}"
    fi
    if [ -n "$DISCORD_TOKEN" ]; then
        echo -e "  Discord: ${GREEN}Enabled${NC}"
    else
        echo -e "  Discord: ${YELLOW}Disabled${NC}"
    fi
    echo ""
    echo -e "${BOLD}To start ShellCore:${NC}"
    echo ""
    echo -e "  ${CYAN}# Auto-detect profile (recommended)${NC}"
    echo -e "  ${GREEN}docker compose up${NC}"
    echo ""
    
    if [ "$PROFILE" = "lite" ]; then
        echo -e "  ${CYAN}# Or use LITE profile${NC}"
        echo -e "  ${GREEN}docker compose -f docker-compose.lite.yml up${NC}"
        echo ""
    elif [ "$PROFILE" = "full" ]; then
        echo -e "  ${CYAN}# Or use FULL profile${NC}"
        echo -e "  ${GREEN}docker compose -f docker-compose.full.yml up${NC}"
        echo ""
    fi
    
    echo -e "${BOLD}Access ShellCore:${NC}"
    echo -e "  Web UI:     http://localhost:8000"
    echo -e "  API Docs:   http://localhost:8000/docs"
    echo -e "  Health:     http://localhost:8000/api/health"
    echo ""
    echo -e "${YELLOW}Need help? Visit: https://github.com/yourusername/shellcore${NC}"
    echo ""
}

# Main menu
main_menu() {
    print_banner
    
    echo "Choose setup method:"
    echo ""
    echo -e "  ${GREEN}1)${NC} Interactive CLI Setup (Recommended)"
    echo -e "  ${BLUE}2)${NC} Web-based Setup Wizard"
    echo -e "  ${CYAN}3)${NC} Quick Setup (use defaults)"
    echo -e "  ${YELLOW}4)${NC} Check Prerequisites Only"
    echo ""
    echo -ne "Enter choice [1-4]: "
    read CHOICE
    
    case $CHOICE in
        1)
            run_cli_setup
            ;;
        2)
            run_web_setup
            ;;
        3)
            run_quick_setup
            ;;
        4)
            check_prerequisites
            ;;
        *)
            echo -e "${RED}Invalid choice${NC}"
            exit 1
            ;;
    esac
}

# CLI Setup
run_cli_setup() {
    print_banner
    check_prerequisites
    detect_hardware
    prompt_api_keys
    select_profile
    create_env_file
    create_config_file
    setup_directories
    print_final_instructions
}

# Web Setup
run_web_setup() {
    print_banner
    check_prerequisites
    
    echo -e "${BLUE}🌐 Web Setup Wizard${NC}"
    echo ""
    echo "The web wizard will open in your browser."
    echo "Follow the instructions there, then return here."
    echo ""
    echo -ne "Press Enter to continue..."
    read
    
    # Try to open browser
    if command -v xdg-open &> /dev/null; then
        xdg-open http://localhost:8080 &
    elif command -v open &> /dev/null; then
        open http://localhost:8080 &
    fi
    
    start_web_wizard
    
    echo ""
    echo -e "${GREEN}Web wizard closed.${NC}"
    echo ""
    echo -ne "Did you complete the web setup? [y/N]: "
    read COMPLETED
    
    if [[ $COMPLETED =~ ^[Yy]$ ]]; then
        setup_directories
        print_final_instructions
    else
        echo -e "${YELLOW}Please run the setup again.${NC}"
    fi
}

# Quick Setup
run_quick_setup() {
    print_banner
    check_prerequisites
    
    echo -e "${BLUE}⚡ Quick Setup${NC}"
    echo ""
    echo "This will create default configuration files."
    echo "You'll need to edit .env to add your API keys."
    echo ""
    echo -ne "Continue? [y/N]: "
    read CONFIRM
    
    if [[ ! $CONFIRM =~ ^[Yy]$ ]]; then
        exit 0
    fi
    
    PROFILE="auto"
    OPENAI_KEY="your_openai_api_key_here"
    OPENAI_MODEL="gpt-4o-mini"
    TELEGRAM_TOKEN=""
    DISCORD_TOKEN=""
    
    create_env_file
    create_config_file
    setup_directories
    
    echo ""
    echo -e "${GREEN}✅ Quick setup complete!${NC}"
    echo ""
    echo -e "${YELLOW}⚠️  IMPORTANT: Edit .env and add your OpenAI API key!${NC}"
    echo ""
    echo -e "  ${CYAN}nano .env${NC}  or  ${CYAN}vim .env${NC}"
    echo ""
    echo -e "Then start ShellCore with: ${GREEN}docker compose up${NC}"
    echo ""
}

# Direct setup (no menu) - for automated installs
run_direct_setup() {
    check_prerequisites
    detect_hardware
    prompt_api_keys
    select_profile
    create_env_file
    create_config_file
    setup_directories
    print_final_instructions
}

# Main
if [ "$1" = "--cli" ] || [ "$1" = "-c" ]; then
    run_cli_setup
elif [ "$1" = "--web" ] || [ "$1" = "-w" ]; then
    run_web_setup
elif [ "$1" = "--quick" ] || [ "$1" = "-q" ]; then
    run_quick_setup
elif [ "$1" = "--help" ] || [ "$1" = "-h" ]; then
    echo "ShellCore Setup Script"
    echo ""
    echo "Usage: ./setup.sh [option]"
    echo ""
    echo "Options:"
    echo "  --cli, -c      Interactive CLI setup (default)"
    echo "  --web, -w      Web-based setup wizard"
    echo "  --quick, -q    Quick setup with defaults"
    echo "  --help, -h     Show this help"
    echo ""
    echo "Without options, shows the setup menu."
    exit 0
else
    # Check if running in non-interactive mode
    if [ -t 0 ]; then
        main_menu
    else
        # Non-interactive, use quick setup
        run_quick_setup
    fi
fi
