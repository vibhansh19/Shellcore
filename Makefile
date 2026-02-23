# ShellCore Makefile
# Simple commands for common operations

.PHONY: help setup start stop restart logs status update clean

# Default target
help:
	@echo "🐚 ShellCore - Available Commands:"
	@echo ""
	@echo "  make setup      - Run interactive setup wizard"
	@echo "  make start      - Start ShellCore"
	@echo "  make stop       - Stop ShellCore"
	@echo "  make restart    - Restart ShellCore"
	@echo "  make logs       - View logs"
	@echo "  make status     - Check system status"
	@echo "  make update     - Update to latest version"
	@echo "  make clean      - Remove containers and data"
	@echo "  make backup     - Backup data directory"
	@echo ""

# Setup
setup:
	@./setup.sh

# Start ShellCore
start:
	@echo "🚀 Starting ShellCore..."
	@docker compose up -d
	@echo "✅ ShellCore started!"
	@echo "   Web UI: http://localhost:8000"

# Start with logs
start-fg:
	@echo "🚀 Starting ShellCore..."
	@docker compose up

# Stop ShellCore
stop:
	@echo "🛑 Stopping ShellCore..."
	@docker compose down
	@echo "✅ ShellCore stopped"

# Restart
restart:
	@echo "🔄 Restarting ShellCore..."
	@docker compose restart
	@echo "✅ ShellCore restarted"

# View logs
logs:
	@docker compose logs -f

# Check status
status:
	@echo "📊 ShellCore Status:"
	@docker compose ps
	@echo ""
	@echo "🌐 Health Check:"
	@curl -s http://localhost:8000/api/health || echo "   ShellCore not running"

# Update to latest
update:
	@echo "⬇️  Updating ShellCore..."
	@git pull
	@docker compose pull
	@docker compose up -d --build
	@echo "✅ Update complete!"

# Backup data
backup:
	@echo "💾 Backing up data..."
	@mkdir -p backups
	@tar -czf backups/shellcore-backup-$$(date +%Y%m%d-%H%M%S).tar.gz data/
	@echo "✅ Backup created in backups/"

# Clean up
clean:
	@echo "🧹 Cleaning up..."
	@docker compose down -v
	@echo "✅ Containers removed"
	@echo "⚠️  Data in ./data/ preserved. Run 'make clean-all' to remove everything."

# Clean everything including data
clean-all:
	@echo "🧹 Cleaning up everything..."
	@docker compose down -v
	@rm -rf data/
	@echo "✅ Everything cleaned"

# Development
dev:
	@echo "🔧 Starting in development mode..."
	@cd src && python main.py

# Install dependencies
deps:
	@pip install -r requirements.nano.txt

# Run tests
test:
	@pytest tests/ -v

# Format code
format:
	@black src/ tests/
	@isort src/ tests/

# Lint
lint:
	@flake8 src/ tests/
	@mypy src/
