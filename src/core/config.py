"""
ShellCore Configuration Module
Profile-based configuration management.
"""

import os
from enum import Enum
from pathlib import Path
from typing import Optional, List
from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
import yaml


class Profile(str, Enum):
    """Resource tiers for ShellCore."""
    NANO = "nano"      # 256-512MB RAM
    LITE = "lite"      # 512MB-1.5GB RAM
    FULL = "full"      # 2GB+ RAM
    AUTO = "auto"      # Auto-detect


class LLMConfig(BaseSettings):
    """LLM configuration."""
    model_config = SettingsConfigDict(env_prefix="LLM_")
    
    provider: str = "openai"
    model: str = "gpt-4o-mini"
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    max_tokens: int = 8192
    temperature: float = 0.7
    streaming: bool = True
    context_window: int = 8192
    summarize_after: int = 6000


class ChannelConfig(BaseSettings):
    """Channel adapter configuration."""
    enabled: bool = True
    bot_token: Optional[str] = None
    webhook_url: Optional[str] = None
    session_path: Optional[str] = None
    memory_limit_mb: Optional[int] = None


class ChannelsConfig(BaseSettings):
    """All channels configuration."""
    telegram: ChannelConfig = Field(default_factory=lambda: ChannelConfig(enabled=True))
    discord: ChannelConfig = Field(default_factory=lambda: ChannelConfig(enabled=True))
    whatsapp: ChannelConfig = Field(default_factory=lambda: ChannelConfig(enabled=False))
    webchat: ChannelConfig = Field(default_factory=lambda: ChannelConfig(enabled=True, port=8000))


class MemoryConfig(BaseSettings):
    """Memory system configuration."""
    backend: str = "auto"  # auto | sqlite | sqlite-vss | chroma | pgvector
    sqlite_path: str = "./data/shellcore.db"
    wal_mode: bool = True
    vector_dimensions: int = 384
    similarity_threshold: float = 0.75


class PluginSandboxConfig(BaseSettings):
    """Plugin sandbox configuration."""
    type: str = "auto"  # auto | file | docker | dind
    read_only: bool = True
    network_access: bool = False
    max_cpu_percent: int = 50
    max_memory_mb: int = 64
    docker_memory_limit: str = "128m"


class PluginsConfig(BaseSettings):
    """Plugin system configuration."""
    enabled: bool = True
    directory: str = "./plugins"
    sandbox: PluginSandboxConfig = Field(default_factory=PluginSandboxConfig)


class SecurityConfig(BaseSettings):
    """Security configuration."""
    vault_enabled: bool = True
    encryption: str = "AES-256-GCM"
    key_path: str = "./data/vault.key"
    audit_enabled: bool = True
    audit_retention_days: int = 30
    audit_path: str = "./data/audit.db"


class EventBusConfig(BaseSettings):
    """Event bus configuration."""
    type: str = "auto"  # auto | asyncio | redis
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0


class PerformanceConfig(BaseSettings):
    """Performance tuning configuration."""
    lazy_imports: bool = True
    gc_threshold: List[int] = Field(default_factory=lambda: [700, 10, 10])
    uvicorn_workers: int = 1
    message_batch_window_ms: int = 500


class Settings:
    """ShellCore settings manager with profile support."""
    
    def __init__(self):
        self._profile: Profile = Profile.AUTO
        self._config_path = os.getenv("SHELLCORE_CONFIG", "config.yaml")
        self._load_config()
    
    def _load_config(self):
        """Load configuration from YAML file."""
        if Path(self._config_path).exists():
            with open(self._config_path, "r") as f:
                config = yaml.safe_load(f)
        else:
            config = {}
        
        # Profile selection
        profile_str = config.get("profile", "auto").lower()
        self._profile = Profile(profile_str)
        
        # Agent config
        agent_config = config.get("agent", {})
        self.llm = LLMConfig(**agent_config.get("llm", {}))
        
        # Channels config
        channels_config = config.get("channels", {})
        self.channels = ChannelsConfig(
            telegram=ChannelConfig(**channels_config.get("telegram", {})),
            discord=ChannelConfig(**channels_config.get("discord", {})),
            whatsapp=ChannelConfig(**channels_config.get("whatsapp", {})),
            webchat=ChannelConfig(**channels_config.get("webchat", {})),
        )
        
        # Memory config
        memory_config = config.get("memory", {})
        self.memory = MemoryConfig(**memory_config)
        
        # Plugins config
        plugins_config = config.get("plugins", {})
        sandbox_config = plugins_config.get("sandbox", {})
        self.plugins = PluginsConfig(
            enabled=plugins_config.get("enabled", True),
            directory=plugins_config.get("directory", "./plugins"),
            sandbox=PluginSandboxConfig(**sandbox_config),
        )
        
        # Security config
        security_config = config.get("security", {})
        self.security = SecurityConfig(
            vault_enabled=security_config.get("vault", {}).get("enabled", True),
            encryption=security_config.get("vault", {}).get("encryption", "AES-256-GCM"),
            key_path=security_config.get("vault", {}).get("key_path", "./data/vault.key"),
            audit_enabled=security_config.get("audit", {}).get("enabled", True),
            audit_retention_days=security_config.get("audit", {}).get("retention_days", 30),
            audit_path=security_config.get("audit", {}).get("path", "./data/audit.db"),
        )
        
        # Event bus config
        event_bus_config = config.get("event_bus", {})
        self.event_bus = EventBusConfig(**event_bus_config)
        
        # Performance config
        perf_config = config.get("performance", {})
        self.performance = PerformanceConfig(**perf_config)
        
        # Logging config
        logging_config = config.get("logging", {})
        self.log_level = logging_config.get("level", "INFO")
        self.log_format = logging_config.get("format", "[{asctime}] {levelname}: {message}")
        self.log_file = logging_config.get("file", "./data/shellcore.log")
    
    @property
    def profile(self) -> Profile:
        """Get current profile."""
        return self._profile
    
    def set_profile(self, profile: Profile):
        """Set profile (used by auto-detection)."""
        self._profile = profile
        self._apply_profile_overrides()
    
    def _apply_profile_overrides(self):
        """Apply profile-specific overrides."""
        if self._profile == Profile.NANO:
            # NANO overrides
            self.llm.context_window = min(self.llm.context_window, 8192)
            self.llm.max_tokens = min(self.llm.max_tokens, 8192)
            self.performance.uvicorn_workers = 1
            # Disable WhatsApp in NANO
            self.channels.whatsapp.enabled = False
            # Force asyncio event bus
            self.event_bus.type = "asyncio"
            # Force SQLite backend
            self.memory.backend = "sqlite"
            # File-based sandbox
            self.plugins.sandbox.type = "file"
            
        elif self._profile == Profile.LITE:
            # LITE overrides
            self.llm.context_window = min(self.llm.context_window, 16384)
            self.performance.uvicorn_workers = min(self.performance.uvicorn_workers, 2)
            # Allow Redis if available
            if self.event_bus.type == "auto":
                self.event_bus.type = "redis"
            # Allow sqlite-vss
            if self.memory.backend == "auto":
                self.memory.backend = "sqlite-vss"
            # Docker sandbox
            if self.plugins.sandbox.type == "auto":
                self.plugins.sandbox.type = "docker"
                
        elif self._profile == Profile.FULL:
            # FULL - no restrictions
            if self.event_bus.type == "auto":
                self.event_bus.type = "redis"
            if self.memory.backend == "auto":
                self.memory.backend = "chroma"
            if self.plugins.sandbox.type == "auto":
                self.plugins.sandbox.type = "dind"
    
    def is_feature_available(self, feature: str) -> bool:
        """Check if a feature is available in current profile."""
        feature_map = {
            "redis": self._profile in (Profile.LITE, Profile.FULL),
            "chroma": self._profile == Profile.FULL,
            "sqlite-vss": self._profile in (Profile.LITE, Profile.FULL),
            "whatsapp": self._profile in (Profile.LITE, Profile.FULL),
            "prometheus": self._profile == Profile.FULL,
            "docker_sandbox": self._profile in (Profile.LITE, Profile.FULL),
            "dind_sandbox": self._profile == Profile.FULL,
            "postgresql": self._profile == Profile.FULL,
            "react_ui": self._profile in (Profile.LITE, Profile.FULL),
            "go_sidecar": self._profile in (Profile.LITE, Profile.FULL),
        }
        return feature_map.get(feature, False)


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
