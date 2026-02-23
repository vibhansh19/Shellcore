"""
ShellCore Hardware Auto-Detection Module
Detects available resources and suggests the optimal profile.
"""

import logging
import platform
from dataclasses import dataclass
from typing import Optional

import psutil

from .config import Profile


@dataclass
class HardwareInfo:
    """Hardware information container."""
    total_ram_mb: int
    available_ram_mb: int
    cpu_cores: int
    cpu_freq_mhz: Optional[float]
    is_arm: bool
    architecture: str
    platform: str


class HardwareDetector:
    """Detects hardware capabilities and recommends profile."""
    
    # Profile thresholds (available RAM in MB)
    THRESHOLD_NANO = 768      # < 768MB = NANO
    THRESHOLD_LITE = 1800     # < 1800MB = LITE
    MINIMUM_RAM = 256         # Below this, warn user
    
    def __init__(self):
        self.logger = logging.getLogger("shellcore.hardware")
    
    def get_available_ram_mb(self) -> float:
        """Get available RAM in MB."""
        mem = psutil.virtual_memory()
        return mem.available / 1024 / 1024
    
    def get_total_ram_mb(self) -> int:
        """Get total RAM in MB."""
        mem = psutil.virtual_memory()
        return int(mem.total / 1024 / 1024)
    
    def get_hardware_info(self) -> HardwareInfo:
        """Get complete hardware information."""
        mem = psutil.virtual_memory()
        cpu_freq = psutil.cpu_freq()
        
        # Detect ARM architecture
        machine = platform.machine().lower()
        is_arm = any(arm in machine for arm in ['arm', 'aarch'])
        
        return HardwareInfo(
            total_ram_mb=int(mem.total / 1024 / 1024),
            available_ram_mb=mem.available / 1024 / 1024,
            cpu_cores=psutil.cpu_count(),
            cpu_freq_mhz=cpu_freq.current if cpu_freq else None,
            is_arm=is_arm,
            architecture=platform.machine(),
            platform=platform.platform(),
        )
    
    def detect_profile(self) -> Profile:
        """
        Detect the best profile based on available hardware.
        
        Returns:
            Profile: Recommended profile (NANO, LITE, or FULL)
        """
        available_ram = self.get_available_ram_mb()
        
        if available_ram < self.MINIMUM_RAM:
            self.logger.warning(
                f"ShellCore needs at least {self.MINIMUM_RAM}MB. "
                f"Performance may suffer. (Available: {available_ram:.0f}MB)"
            )
            return Profile.NANO
        
        elif available_ram < self.THRESHOLD_NANO:
            # Pi / cheap VPS
            self.logger.info(
                f"Auto-selected: NANO (available: {available_ram:.0f}MB)"
            )
            return Profile.NANO
        
        elif available_ram < self.THRESHOLD_LITE:
            # 1GB VPS / old laptop
            self.logger.info(
                f"Auto-selected: LITE (available: {available_ram:.0f}MB)"
            )
            return Profile.LITE
        
        else:
            # Modern hardware
            self.logger.info(
                f"Auto-selected: FULL (available: {available_ram:.0f}MB)"
            )
            return Profile.FULL
    
    def get_profile_recommendation(self) -> dict:
        """Get detailed profile recommendation with reasoning."""
        hw_info = self.get_hardware_info()
        profile = self.detect_profile()
        
        recommendations = {
            Profile.NANO: {
                "name": "NANO",
                "description": "Ultra-lightweight mode for Raspberry Pi and 512MB VPS",
                "features": [
                    "Core agent with asyncio queue (no Redis)",
                    "SQLite keyword memory (no vector search)",
                    "Telegram + Discord channels",
                    "Static HTML Web UI",
                    "File-based plugin sandbox",
                ],
                "ram_estimate": "~70 MB",
                "limitations": [
                    "WhatsApp not available (requires ~180MB)",
                    "No vector semantic search",
                    "Single-worker web server",
                ],
            },
            Profile.LITE: {
                "name": "LITE",
                "description": "Balanced mode for 1GB VPS and older hardware",
                "features": [
                    "Redis event bus for multi-agent messaging",
                    "sqlite-vss for semantic memory",
                    "WhatsApp support (memory-capped)",
                    "React Web UI",
                    "Docker plugin sandbox",
                ],
                "ram_estimate": "~128 MB (without WhatsApp)",
                "limitations": [
                    "No Prometheus/Grafana by default",
                    "Limited concurrent workers",
                ],
            },
            Profile.FULL: {
                "name": "FULL",
                "description": "Complete feature set for modern hardware",
                "features": [
                    "Chroma or pgvector for full semantic search",
                    "Prometheus + Grafana monitoring",
                    "Docker-in-Docker plugin sandbox",
                    "PostgreSQL support",
                    "Signal + Matrix channels",
                    "FIDO2 hardware key support",
                ],
                "ram_estimate": "~573 MB",
                "limitations": [],
            },
        }
        
        return {
            "detected_profile": profile.value,
            "hardware": {
                "total_ram_mb": hw_info.total_ram_mb,
                "available_ram_mb": round(hw_info.available_ram_mb, 1),
                "cpu_cores": hw_info.cpu_cores,
                "cpu_freq_mhz": round(hw_info.cpu_freq_mhz, 0) if hw_info.cpu_freq_mhz else None,
                "architecture": hw_info.architecture,
                "is_arm": hw_info.is_arm,
            },
            "recommendation": recommendations[profile],
            "can_upgrade": profile != Profile.FULL,
            "can_downgrade": profile != Profile.NANO,
        }
    
    def validate_profile_compatibility(self, desired_profile: Profile) -> tuple[bool, str]:
        """
        Validate if a desired profile is compatible with current hardware.
        
        Returns:
            Tuple of (is_compatible, message)
        """
        hw_info = self.get_hardware_info()
        available_ram = hw_info.available_ram_mb
        
        min_ram = {
            Profile.NANO: 256,
            Profile.LITE: 512,
            Profile.FULL: 2048,
        }
        
        required = min_ram.get(desired_profile, 256)
        
        if available_ram < required:
            return False, (
                f"Profile '{desired_profile.value}' requires at least {required}MB RAM. "
                f"Current available: {available_ram:.0f}MB. "
                f"Consider using a lower profile or upgrading hardware."
            )
        
        return True, f"Profile '{desired_profile.value}' is compatible with current hardware."


def print_hardware_report():
    """Print a formatted hardware detection report."""
    detector = HardwareDetector()
    info = detector.get_hardware_info()
    profile = detector.detect_profile()
    
    print("\n" + "=" * 50)
    print("  ShellCore Hardware Detection Report")
    print("=" * 50)
    print(f"  Platform:     {info.platform}")
    print(f"  Architecture: {info.architecture}")
    print(f"  ARM Device:   {'Yes' if info.is_arm else 'No'}")
    print(f"  CPU Cores:    {info.cpu_cores}")
    if info.cpu_freq_mhz:
        print(f"  CPU Freq:     {info.cpu_freq_mhz:.0f} MHz")
    print("-" * 50)
    print(f"  Total RAM:    {info.total_ram_mb} MB")
    print(f"  Available:    {info.available_ram_mb:.0f} MB")
    print("-" * 50)
    print(f"  Profile:      {profile.value.upper()}")
    print("=" * 50 + "\n")


if __name__ == "__main__":
    print_hardware_report()
