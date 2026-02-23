"""
ShellCore Logging Setup
Profile-aware logging configuration.
"""

import logging
import sys
from pathlib import Path


def setup_logging(settings):
    """
    Setup logging for ShellCore.
    
    Args:
        settings: ShellCore settings
    """
    # Determine log level
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    
    # Create formatter
    formatter = logging.Formatter(
        fmt=settings.log_format,
        style="{",
    )
    
    # Setup root logger
    root_logger = logging.getLogger("shellcore")
    root_logger.setLevel(level)
    
    # Remove existing handlers
    root_logger.handlers = []
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)
    
    # File handler (if configured)
    if settings.log_file:
        log_path = Path(settings.log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.FileHandler(log_path)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
    
    # Profile-specific adjustments
    if settings.profile.value == "nano":
        # Quiet mode for NANO - reduce third-party logging
        logging.getLogger("httpx").setLevel(logging.WARNING)
        logging.getLogger("httpcore").setLevel(logging.WARNING)
        logging.getLogger("telegram").setLevel(logging.WARNING)
        logging.getLogger("discord").setLevel(logging.WARNING)
    
    root_logger.debug(f"[Logging] Initialized with level {settings.log_level}")
