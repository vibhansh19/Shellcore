"""
ShellCore First-Run Detection and Setup
Automatically detects if setup is needed and guides users.
"""

import logging
import os
import sys
from pathlib import Path


class FirstRunManager:
    """
    Manages first-run experience for ShellCore.
    Detects missing configuration and guides users through setup.
    """
    
    SETUP_MARKER = ".setup_complete"
    
    def __init__(self, base_path: str = "."):
        self.logger = logging.getLogger("shellcore.firstrun")
        self.base_path = Path(base_path)
        self.setup_marker = self.base_path / self.SETUP_MARKER
    
    def is_first_run(self) -> bool:
        """Check if this is the first run (setup needed)."""
        # Check for .env file
        env_exists = (self.base_path / ".env").exists()
        
        # Check for config.yaml
        config_exists = (self.base_path / "config.yaml").exists()
        
        # Check for setup marker
        marker_exists = self.setup_marker.exists()
        
        # First run if config files missing or marker not present
        return not (env_exists and config_exists and marker_exists)
    
    def mark_setup_complete(self):
        """Mark setup as complete."""
        self.setup_marker.touch()
        self.logger.info("[FirstRun] Setup marked as complete")
    
    def get_missing_requirements(self) -> list:
        """Get list of missing requirements."""
        missing = []
        
        if not (self.base_path / ".env").exists():
            missing.append(".env file (API keys)")
        
        if not (self.base_path / "config.yaml").exists():
            missing.append("config.yaml (configuration)")
        
        return missing
    
    def print_setup_banner(self):
        """Print first-run setup banner."""
        banner = """
╔══════════════════════════════════════════════════════════════════╗
║                                                                  ║
║   🐚  ShellCore - First Run Setup                               ║
║                                                                  ║
║   Welcome! It looks like this is your first time running        ║
║   ShellCore. Let's get you set up quickly.                      ║
║                                                                  ║
╚══════════════════════════════════════════════════════════════════╝
        """
        print(banner)
    
    def print_quick_setup_instructions(self):
        """Print quick setup instructions."""
        print("""
📋 Quick Setup Options:

1️⃣  Interactive Setup (Recommended):
    Run: ./setup.sh

2️⃣  Web-based Setup Wizard:
    Run: ./setup.sh --web

3️⃣  Manual Setup:
    a) Copy config.example.yaml to config.yaml
    b) Copy .env.example to .env
    c) Edit .env and add your OpenAI API key
    d) Run: docker compose up

📖 Documentation: https://github.com/yourusername/shellcore
        """)
    
    def check_environment_variables(self) -> dict:
        """Check if required environment variables are set."""
        from dotenv import load_dotenv
        
        # Load .env if exists
        env_path = self.base_path / ".env"
        if env_path.exists():
            load_dotenv(env_path)
        
        checks = {
            "openai_key": bool(os.getenv("OPENAI_API_KEY")),
            "profile": os.getenv("PROFILE", "auto"),
        }
        
        return checks
    
    def validate_setup(self) -> tuple[bool, list]:
        """
        Validate the current setup.
        
        Returns:
            Tuple of (is_valid, list_of_issues)
        """
        issues = []
        
        # Check config files exist
        if not (self.base_path / ".env").exists():
            issues.append("Missing .env file")
        
        if not (self.base_path / "config.yaml").exists():
            issues.append("Missing config.yaml file")
        
        # Check OpenAI API key
        env_checks = self.check_environment_variables()
        if not env_checks["openai_key"]:
            issues.append("OPENAI_API_KEY not set in .env")
        
        # Check Docker
        import subprocess
        try:
            result = subprocess.run(
                ["docker", "--version"],
                capture_output=True,
                timeout=5,
            )
            if result.returncode != 0:
                issues.append("Docker not available")
        except (subprocess.TimeoutExpired, FileNotFoundError):
            issues.append("Docker not installed")
        
        return len(issues) == 0, issues
    
    def run_setup_wizard(self):
        """Run the interactive setup wizard."""
        self.print_setup_banner()
        
        missing = self.get_missing_requirements()
        if missing:
            print(f"📦 Missing: {', '.join(missing)}")
            print("")
        
        self.print_quick_setup_instructions()
        
        # Ask user what to do
        print("")
        print("What would you like to do?")
        print("  1) Run interactive setup now")
        print("  2) Start web setup wizard")
        print("  3) Exit and setup manually")
        print("")
        
        try:
            choice = input("Enter choice [1-3]: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n👋 Goodbye!")
            sys.exit(0)
        
        if choice == "1":
            # Run setup script
            setup_script = self.base_path / "setup.sh"
            if setup_script.exists():
                os.execv("/bin/bash", ["bash", str(setup_script)])
            else:
                print("❌ Setup script not found!")
                sys.exit(1)
        
        elif choice == "2":
            # Start web wizard
            import subprocess
            import webbrowser
            import time
            
            print("🌐 Starting web setup wizard...")
            print("   Opening http://localhost:8080")
            print("")
            
            # Start HTTP server
            setup_dir = self.base_path / "setup"
            if setup_dir.exists():
                # Open browser
                webbrowser.open("http://localhost:8080")
                
                # Start server
                try:
                    subprocess.run(
                        [sys.executable, "-m", "http.server", "8080"],
                        cwd=str(setup_dir),
                        timeout=300,
                    )
                except subprocess.TimeoutExpired:
                    pass
            else:
                print("❌ Setup directory not found!")
        
        else:
            print("👋 Please complete setup and run again.")
            sys.exit(0)
    
    def auto_setup_if_needed(self) -> bool:
        """
        Check if setup is needed and handle it.
        
        Returns:
            True if setup is complete and can continue
            False if setup was needed and user needs to restart
        """
        if not self.is_first_run():
            # Validate existing setup
            is_valid, issues = self.validate_setup()
            if is_valid:
                return True
            else:
                self.logger.warning(f"[FirstRun] Setup validation failed: {issues}")
                print("⚠️  Some configuration issues detected:")
                for issue in issues:
                    print(f"   - {issue}")
                print("")
        
        # Need setup
        self.run_setup_wizard()
        return False


def check_first_run():
    """
    Convenience function to check first run on startup.
    Call this early in main.py before starting the application.
    """
    manager = FirstRunManager()
    
    if not manager.auto_setup_if_needed():
        # Setup was needed, user needs to restart
        sys.exit(0)
    
    # Setup is complete
    return True
