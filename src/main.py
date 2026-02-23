#!/usr/bin/env python3
"""
ShellCore - AI Agent Platform
Runs Anywhere. Even on a Raspberry Pi.

Main entry point with profile-based initialization.
"""

import asyncio
import gc
import logging
import os
import sys
import time
from contextlib import asynccontextmanager

# Check for first run before importing heavy dependencies
# This allows the setup wizard to run without requiring all dependencies
if os.getenv("SHELLCORE_SKIP_SETUP_CHECK") != "1":
    try:
        # Quick check for config files
        if not (os.path.exists(".env") and os.path.exists("config.yaml")):
            print("🐚 ShellCore - First Run Detected")
            print("")
            print("📦 Missing configuration files!")
            print("")
            print("Quick setup options:")
            print("  1) Run: ./setup.sh")
            print("  2) Or manually copy config.example.yaml → config.yaml")
            print("     and .env.example → .env, then edit .env")
            print("")
            print("📖 Docs: https://github.com/yourusername/shellcore")
            print("")
            sys.exit(1)
    except Exception:
        pass

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from core.config import Settings, get_settings
from core.hardware_detector import HardwareDetector, Profile
from core.event_bus import EventBus
from core.agent import ShellCoreAgent
from web.routes import router as web_router
from utils.logging import setup_logging


# Startup timestamp for performance measurement
_start_time = time.time()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager - startup and shutdown."""
    settings = get_settings()
    
    # Startup
    logger = logging.getLogger("shellcore")
    logger.info(f"[ShellCore] Profile: {settings.profile.value.upper()}")
    logger.info(f"[ShellCore] Starting initialization...")
    
    # Initialize event bus
    app.state.event_bus = EventBus(settings)
    await app.state.event_bus.start()
    
    # Initialize agent
    app.state.agent = ShellCoreAgent(settings, app.state.event_bus)
    await app.state.agent.initialize()
    
    # Log startup time and resource usage
    startup_time = time.time() - _start_time
    import psutil
    process = psutil.Process()
    memory_mb = process.memory_info().rss / 1024 / 1024
    
    logger.info(f"[ShellCore] Ready in {startup_time:.1f}s | RAM: {memory_mb:.0f} MB")
    
    yield
    
    # Shutdown
    logger.info("[ShellCore] Shutting down...")
    await app.state.agent.shutdown()
    await app.state.event_bus.stop()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    
    # Setup logging
    setup_logging(settings)
    logger = logging.getLogger("shellcore")
    
    # Detect hardware and select profile if auto
    if settings.profile == Profile.AUTO:
        detector = HardwareDetector()
        profile = detector.detect_profile()
        settings.set_profile(profile)
        available_ram = detector.get_available_ram_mb()
        logger.info(f"[ShellCore] Auto-selected: {profile.value.upper()} (available: {available_ram:.0f}MB)")
    else:
        logger.info(f"[ShellCore] Manual profile: {settings.profile.value.upper()}")
    
    # Apply GC tuning for low-RAM environments
    if settings.profile in (Profile.NANO, Profile.LITE):
        gc.set_threshold(700, 10, 10)
        logger.debug(f"[ShellCore] GC tuned for {settings.profile.value} profile")
    
    # Create FastAPI app
    app = FastAPI(
        title="ShellCore",
        description="Your AI. Your Rules. Zero Complexity. Any Hardware.",
        version="0.2.0",
        lifespan=lifespan,
        docs_url="/docs" if settings.profile != Profile.NANO else None,
        redoc_url="/redoc" if settings.profile != Profile.NANO else None,
    )
    
    # Include API routes
    app.include_router(web_router, prefix="/api")
    
    # Mount static files (Web UI)
    if settings.profile == Profile.NANO:
        # Static HTML for NANO
        app.mount("/", StaticFiles(directory="web/static", html=True), name="static")
    else:
        # React build for LITE/FULL
        app.mount("/", StaticFiles(directory="web/react", html=True), name="react")
    
    return app


def main():
    """Main entry point."""
    settings = get_settings()
    
    # Determine workers based on profile
    workers = 1
    if settings.profile == Profile.LITE:
        workers = 2
    elif settings.profile == Profile.FULL:
        workers = 4  # Or auto-detect CPU cores
    
    # Run uvicorn
    uvicorn.run(
        "main:create_app",
        host="0.0.0.0",
        port=8000,
        workers=workers if settings.profile != Profile.NANO else 1,
        reload=False,
        factory=True,
        access_log=settings.profile != Profile.NANO,  # Quiet in NANO
    )


if __name__ == "__main__":
    main()
