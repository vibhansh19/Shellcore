"""
ShellCore Hardware Detection Tests
"""

import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from core.hardware_detector import HardwareDetector, HardwareInfo, Profile


class TestHardwareDetector:
    """Test hardware detection."""
    
    def test_detector_creation(self):
        """Test detector can be created."""
        detector = HardwareDetector()
        assert detector is not None
    
    def test_get_available_ram(self):
        """Test RAM detection returns positive value."""
        detector = HardwareDetector()
        ram = detector.get_available_ram_mb()
        assert ram > 0
        assert isinstance(ram, float)
    
    def test_get_total_ram(self):
        """Test total RAM detection returns positive value."""
        detector = HardwareDetector()
        ram = detector.get_total_ram_mb()
        assert ram > 0
        assert isinstance(ram, int)
    
    def test_get_hardware_info(self):
        """Test hardware info collection."""
        detector = HardwareDetector()
        info = detector.get_hardware_info()
        
        assert isinstance(info, HardwareInfo)
        assert info.total_ram_mb > 0
        assert info.available_ram_mb > 0
        assert info.cpu_cores > 0
        assert isinstance(info.is_arm, bool)
        assert info.architecture
    
    def test_detect_profile_returns_valid(self):
        """Test profile detection returns valid profile."""
        detector = HardwareDetector()
        profile = detector.detect_profile()
        
        assert profile in Profile
        assert profile != Profile.AUTO
    
    def test_profile_recommendation_structure(self):
        """Test profile recommendation has expected structure."""
        detector = HardwareDetector()
        rec = detector.get_profile_recommendation()
        
        assert "detected_profile" in rec
        assert "hardware" in rec
        assert "recommendation" in rec
        assert "can_upgrade" in rec
        assert "can_downgrade" in rec
        
        hardware = rec["hardware"]
        assert "total_ram_mb" in hardware
        assert "available_ram_mb" in hardware
        assert "cpu_cores" in hardware
        assert "architecture" in hardware
        assert "is_arm" in hardware


class TestProfileValidation:
    """Test profile validation."""
    
    def test_validate_nano_compatibility(self):
        """Test NANO profile validation."""
        detector = HardwareDetector()
        is_compatible, message = detector.validate_profile_compatibility(Profile.NANO)
        
        # NANO should always be compatible (needs 256MB)
        assert isinstance(is_compatible, bool)
        assert isinstance(message, str)
    
    def test_validate_full_compatibility(self):
        """Test FULL profile validation."""
        detector = HardwareDetector()
        is_compatible, message = detector.validate_profile_compatibility(Profile.FULL)
        
        assert isinstance(is_compatible, bool)
        assert isinstance(message, str)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
