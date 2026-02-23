"""
ShellCore Channel Adapters - Base Classes
Unified interface for all communication channels.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, Optional


class ChannelType(str, Enum):
    """Supported channel types."""
    TELEGRAM = "telegram"
    DISCORD = "discord"
    WHATSAPP = "whatsapp"
    WEBCHAT = "webchat"
    SIGNAL = "signal"
    MATRIX = "matrix"


@dataclass
class Message:
    """Standardized message format across all channels."""
    id: str
    content: str
    channel: ChannelType
    user_id: str
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)
    reply_to: Optional[str] = None


class ChannelAdapter(ABC):
    """Abstract base class for channel adapters."""
    
    def __init__(self, config, event_bus):
        self.config = config
        self.event_bus = event_bus
        self._initialized = False
        self._running = False
    
    @property
    @abstractmethod
    def channel_type(self) -> ChannelType:
        """Return the channel type."""
        pass
    
    @abstractmethod
    async def initialize(self):
        """Initialize the channel adapter."""
        pass
    
    @abstractmethod
    async def shutdown(self):
        """Shutdown the channel adapter."""
        pass
    
    @abstractmethod
    async def send_message(self, user_id: str, content: str, reply_to: Optional[str] = None) -> bool:
        """Send a message to a user."""
        pass
    
    @abstractmethod
    async def receive_message(self, raw_data: Dict) -> Optional[Message]:
        """Convert raw channel data to standardized message."""
        pass
    
    async def publish_message(self, message: Message):
        """Publish received message to event bus."""
        from core.event_bus import EventType
        
        await self.event_bus.publish(
            EventType.MESSAGE_RECEIVED,
            {
                "message": {
                    "id": message.id,
                    "content": message.content,
                    "channel": message.channel.value,
                    "user_id": message.user_id,
                    "timestamp": message.timestamp.isoformat(),
                    "metadata": message.metadata,
                    "reply_to": message.reply_to,
                }
            },
            source=f"channel.{self.channel_type.value}",
        )
