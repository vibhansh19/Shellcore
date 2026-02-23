#!/bin/bash
#
# ShellCore One-Line Installer
# curl -fsSL https://raw.githubusercontent.com/yourusername/shellcore/main/install.sh | bash
#

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

REPO_URL="https://github.com/yourusername/shellcore"
INSTALL_DIR="${INSTALL_DIR:-$HOME/shellcore}"

print_banner() {
    echo -e "${CYAN}"
    echo "    🐚 ==========================================="
    echo "    │                                           │"
    echo "    │   ${BOLD}ShellCore${NC}${CYAN} Installer                    │"
    echo "    │                                           │"
    echo "    │   Your AI. Your Rules. Zero Complexity.   │"
    echo "    │   Any Hardware.                           │"
    echo "    │                                           │"
    echo "    ===========================================${NC}"
    echo ""
}

print_success() {
    echo -e "${GREEN}✓${NC} $1"
}

print_info() {
    echo -e "${BLUE}ℹ${NC} $1"
}

print_error() {
    echo -e "${RED}✗${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}⚠${NC} $1"
}

# Check if command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Detect OS
detect_os() {
    if [[ "$OSTYPE" == "linux-gnu"* ]]; then
        echo "linux"
    elif [[ "$OSTYPE" == "darwin"* ]]; then
        echo "macos"
    elif [[ "$OSTYPE" == "msys" ]] || [[ "$OSTYPE" == "cygwin" ]]; then
        echo "windows"
    else
        echo "unknown"
    fi
}

# Install Docker for Linux
install_docker_linux() {
    print_info "Installing Docker..."
    
    # Detect distro
    if [ -f /etc/os-release ]; then
        . /etc/os-release
        DISTRO=$ID
    else
        DISTRO="unknown"
    fi
    
    case $DISTRO in
        ubuntu|debian)
            curl -fsSL https://get.docker.com -o get-docker.sh
            sudo sh get-docker.sh
            sudo usermod -aG docker $USER
            rm get-docker.sh
            ;;
        fedora|centos|rhel)
            sudo dnf -y install docker
            sudo systemctl enable docker
            sudo systemctl start docker
            sudo usermod -aG docker $USER
            ;;
        arch|manjaro)
            sudo pacman -S --noconfirm docker docker-compose
            sudo systemctl enable docker
            sudo systemctl start docker
            sudo usermod -aG docker $USER
            ;;
        *)
            print_error "Unsupported distribution: $DISTRO"
            print_info "Please install Docker manually: https://docs.docker.com/get-docker/"
            exit 1
            ;;
    esac
    
    print_success "Docker installed successfully"
    print_warning "You may need to log out and back in for group changes to take effect"
}

# Install Docker for macOS
install_docker_macos() {
    print_info "Please install Docker Desktop for Mac:"
    print_info "  https://docs.docker.com/desktop/install/mac-install/"
    exit 1
}

# Check and install prerequisites
check_prerequisites() {
    print_info "Checking prerequisites..."
    
    OS=$(detect_os)
    print_info "Detected OS: $OS"
    
    # Check Git
    if ! command_exists git; then
        print_error "Git is not installed"
        print_info "Please install Git first:"
        
        case $OS in
            linux)
                print_info "  Ubuntu/Debian: sudo apt-get install git"
                print_info "  Fedora: sudo dnf install git"
                print_info "  Arch: sudo pacman -S git"
                ;;
            macos)
                print_info "  brew install git"
                print_info "  Or install Xcode Command Line Tools: xcode-select --install"
                ;;
        esac
        exit 1
    fi
    print_success "Git is installed"
    
    # Check Docker
    if ! command_exists docker; then
        print_warning "Docker is not installed"
        
        case $OS in
            linux)
                read -p "Would you like to install Docker automatically? [y/N] " -n 1 -r
                echo
                if [[ $REPLY =~ ^[Yy]$ ]]; then
                    install_docker_linux
                else
                    print_info "Please install Docker manually: https://docs.docker.com/get-docker/"
                    exit 1
                fi
                ;;
            macos)
                install_docker_macos
                ;;
            *)
                print_error "Please install Docker manually: https://docs.docker.com/get-docker/"
                exit 1
                ;;
        esac
    fi
    print_success "Docker is installed"
    
    # Check Docker Compose
    if ! docker compose version >/dev/null 2>&1 && ! docker-compose version >/dev/null 2>&1; then
        print_warning "Docker Compose not found"
        print_info "Installing Docker Compose..."
        
        # Try to install as plugin
        if command_exists apt-get; then
            sudo apt-get update
            sudo apt-get install -y docker-compose-plugin
        elif command_exists dnf; then
            sudo dnf install -y docker-compose-plugin
        else
            print_error "Please install Docker Compose manually"
            exit 1
        fi
    fi
    print_success "Docker Compose is installed"
}

# Clone repository
clone_repo() {
    if [ -d "$INSTALL_DIR" ]; then
        print_warning "Directory $INSTALL_DIR already exists"
        read -p "Would you like to update it? [y/N] " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            print_info "Updating existing installation..."
            cd "$INSTALL_DIR"
            git pull origin main
        else
            print_info "Using existing installation"
        fi
    else
        print_info "Cloning ShellCore repository..."
        git clone "$REPO_URL.git" "$INSTALL_DIR"
        print_success "Repository cloned to $INSTALL_DIR"
    fi
}

# Run setup
run_setup() {
    cd "$INSTALL_DIR"
    
    print_info "Running interactive setup..."
    ./setup.sh --cli
}

# Create systemd service (Linux only)
create_service() {
    if [ "$(detect_os)" != "linux" ]; then
        return
    fi
    
    read -p "Would you like to create a systemd service to auto-start ShellCore? [y/N] " -n 1 -r
    echo
    
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        print_info "Creating systemd service..."
        
        SERVICE_FILE="/etc/systemd/system/shellcore.service"
        
        sudo tee "$SERVICE_FILE" > /dev/null << EOF
[Unit]
Description=ShellCore AI Agent
Requires=docker.service
After=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=$INSTALL_DIR
ExecStart=/usr/bin/docker compose up -d
ExecStop=/usr/bin/docker compose down
User=$USER

[Install]
WantedBy=multi-user.target
EOF
        
        sudo systemctl daemon-reload
        sudo systemctl enable shellcore
        
        print_success "Systemd service created"
        print_info "Manage with: sudo systemctl {start|stop|restart} shellcore"
    fi
}

# Print final instructions
print_final() {
    echo ""
    echo -e "${GREEN}╔════════════════════════════════════════════════════════════╗${NC}"
    echo -e "${GREEN}║                                                            ║${NC}"
    echo -e "${GREEN}║   🎉 ShellCore Installation Complete!                      ║${NC}"
    echo -e "${GREEN}║                                                            ║${NC}"
    echo -e "${GREEN}╚════════════════════════════════════════════════════════════╝${NC}"
    echo ""
    echo -e "${BOLD}Installation Directory:${NC} $INSTALL_DIR"
    echo ""
    echo -e "${BOLD}Quick Commands:${NC}"
    echo "  cd $INSTALL_DIR"
    echo "  docker compose up          # Start ShellCore"
    echo "  docker compose down        # Stop ShellCore"
    echo "  docker compose logs -f     # View logs"
    echo ""
    echo -e "${BOLD}Access ShellCore:${NC}"
    echo "  Web UI:    http://localhost:8000"
    echo "  API Docs:  http://localhost:8000/docs"
    echo ""
    echo -e "${BOLD}Configuration:${NC}"
    echo "  Edit .env to change API keys"
    echo "  Edit config.yaml for advanced settings"
    echo ""
    echo -e "${CYAN}Happy chatting with your AI! 🐚${NC}"
    echo ""
}

# Main
main() {
    print_banner
    
    # Check for help
    if [ "$1" = "--help" ] || [ "$1" = "-h" ]; then
        echo "ShellCore One-Line Installer"
        echo ""
        echo "Usage:"
        echo "  curl -fsSL $REPO_URL/raw/main/install.sh | bash"
        echo ""
        echo "Environment Variables:"
        echo "  INSTALL_DIR    Installation directory (default: ~/shellcore)"
        echo ""
        exit 0
    fi
    
    print_info "This will install ShellCore to: $INSTALL_DIR"
    read -p "Continue? [Y/n] " -n 1 -r
    echo
    
    if [[ $REPLY =~ ^[Nn]$ ]]; then
        print_info "Installation cancelled"
        exit 0
    fi
    
    check_prerequisites
    clone_repo
    run_setup
    create_service
    print_final
}

main "$@"
