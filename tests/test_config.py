"""
ShellCore Configuration Tests
"""

import pytest
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from core.config import Settings, Profile


class TestProfile:
    """Test profile enumeration."""
    
    def test_profile_values(self):
        """Test profile enum values."""
        assert Profile.NANO.value == "nano"
        assert Profile.LITE.value == "lite"
        assert Profile.FULL.value == "full"
        assert Profile.AUTO.value == "auto"
    
    def test_profile_comparison(self):
        """Test profile comparison."""
        assert Profile.NANO != Profile.LITE
        assert Profile.NANO == Profile.NANO


class TestSettings:
    """Test settings management."""
    
    def test_settings_creation(self):
        """Test settings can be created."""
        settings = Settings()
        assert settings is not None
        assert settings.profile in Profile
    
    def test_profile_override_nano(self):
        """Test NANO profile overrides."""
        settings = Settings()
        settings.set_profile(Profile.NANO)
        
        assert settings.profile == Profile.NANO
        assert settings.llm.context_window <= 8192
        assert not settings.is_feature_available("whatsapp")
        assert not settings.is_feature_available("chroma")
    
    def test_profile_override_lite(self):
        """Test LITE profile overrides."""
        settings = Settings()
        settings.set_profile(Profile.LITE)
        
        assert settings.profile == Profile.LITE
        assert settings.is_feature_available("whatsapp")
        assert settings.is_feature_available("sqlite-vss")
    
    def test_profile_override_full(self):
        """Test FULL profile overrides."""
        settings = Settings()
        settings.set_profile(Profile.FULL)
        
        assert settings.profile == Profile.FULL
        assert settings.is_feature_available("chroma")
        assert settings.is_feature_available("prometheus")


class TestFeatureAvailability:
    """Test feature availability by profile."""
    
    def test_nano_features(self):
        """Test NANO feature availability."""
        settings = Settings()
        settings.set_profile(Profile.NANO)
        
        assert not settings.is_feature_available("redis")
        assert not settings.is_feature_available("chroma")
        assert not settings.is_feature_available("whatsapp")
        assert not settings.is_feature_available("prometheus")
    
    def test_lite_features(self):
        """Test LITE feature availability."""
        settings = Settings()
        settings.set_profile(Profile.LITE)
        
        assert settings.is_feature_available("redis")
        assert settings.is_feature_available("sqlite-vss")
        assert settings.is_feature_available("whatsapp")
        assert not settings.is_feature_available("chroma")
    
    def test_full_features(self):
        """Test FULL feature availability."""
        settings = Settings()
        settings.set_profile(Profile.FULL)
        
        assert settings.is_feature_available("redis")
        assert settings.is_feature_available("chroma")
        assert settings.is_feature_available("whatsapp")
        assert settings.is_feature_available("prometheus")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
