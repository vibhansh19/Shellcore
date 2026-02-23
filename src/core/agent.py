"""
ShellCore Agent Module
Main AI agent orchestrator with profile-aware capabilities.
"""

import asyncio
import logging
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Any

from core.config import Settings, Profile
from core.event_bus import EventBus, EventType
from channels.base import Message, ChannelType
from memory.base import MemoryBackend
from security.vault import Vault
from security.audit import AuditLogger


class ShellCoreAgent:
    """
    Main ShellCore AI Agent.
    Orchestrates channels, memory, LLM, and plugins.
    """
    
    def __init__(self, settings: Settings, event_bus: EventBus):
        self.settings = settings
        self.event_bus = event_bus
        self.logger = logging.getLogger("shellcore.agent")
        
        # Core components
        self._channels: Dict[ChannelType, Any] = {}
        self._memory: Optional[MemoryBackend] = None
        self._vault: Optional[Vault] = None
        self._audit: Optional[AuditLogger] = None
        
        # State
        self._initialized = False
        self._running = False
        self._message_batch: List[Message] = []
        self._batch_timer: Optional[asyncio.Task] = None
    
    async def initialize(self):
        """Initialize the agent and all components."""
        self.logger.info("[Agent] Initializing...")
        
        # Initialize security components
        if self.settings.security.vault_enabled:
            self._vault = Vault(self.settings)
            await self._vault.initialize()
            self.logger.info("[Agent] Vault initialized")
        
        if self.settings.security.audit_enabled:
            self._audit = AuditLogger(self.settings)
            await self._audit.initialize()
            self.logger.info("[Agent] Audit logger initialized")
        
        # Initialize memory backend
        self._memory = await self._create_memory_backend()
        await self._memory.initialize()
        self.logger.info(f"[Agent] Memory backend: {self._memory.__class__.__name__}")
        
        # Initialize channels
        await self._initialize_channels()
        
        # Subscribe to events
        await self.event_bus.subscribe(EventType.MESSAGE_RECEIVED, self._on_message_received)
        
        self._initialized = True
        self._running = True
        self.logger.info("[Agent] Initialization complete")
    
    async def _create_memory_backend(self) -> MemoryBackend:
        """Create appropriate memory backend based on profile."""
        backend_type = self.settings.memory.backend
        
        if backend_type == "sqlite":
            from memory.sqlite_backend import SQLiteMemoryBackend
            return SQLiteMemoryBackend(self.settings)
        
        elif backend_type == "sqlite-vss":
            from memory.sqlite_vss_backend import SQLiteVSSBackend
            return SQLiteVSSBackend(self.settings)
        
        elif backend_type == "chroma":
            from memory.chroma_backend import ChromaMemoryBackend
            return ChromaMemoryBackend(self.settings)
        
        else:
            # Fallback to SQLite
            from memory.sqlite_backend import SQLiteMemoryBackend
            return SQLiteMemoryBackend(self.settings)
    
    async def _initialize_channels(self):
        """Initialize enabled channel adapters."""
        channels_config = self.settings.channels
        
        # Telegram
        if channels_config.telegram.enabled and self._is_channel_available("telegram"):
            from channels.telegram import TelegramChannel
            channel = TelegramChannel(self.settings.channels.telegram, self.event_bus)
            await channel.initialize()
            self._channels[ChannelType.TELEGRAM] = channel
            self.logger.info("[Agent] Telegram channel initialized")
        
        # Discord
        if channels_config.discord.enabled and self._is_channel_available("discord"):
            from channels.discord import DiscordChannel
            channel = DiscordChannel(self.settings.channels.discord, self.event_bus)
            await channel.initialize()
            self._channels[ChannelType.DISCORD] = channel
            self.logger.info("[Agent] Discord channel initialized")
        
        # WhatsApp (LITE/FULL only)
        if channels_config.whatsapp.enabled:
            if self.settings.is_feature_available("whatsapp"):
                from channels.whatsapp import WhatsAppChannel
                channel = WhatsAppChannel(self.settings.channels.whatsapp, self.event_bus)
                await channel.initialize()
                self._channels[ChannelType.WHATSAPP] = channel
                self.logger.info("[Agent] WhatsApp channel initialized")
            else:
                self.logger.warning(
                    "[Agent] WhatsApp not available in NANO mode. "
                    "Switch to LITE profile or use Telegram instead."
                )
        
        # WebChat
        if channels_config.webchat.enabled:
            from channels.webchat import WebChatChannel
            channel = WebChatChannel(self.settings.channels.webchat, self.event_bus)
            await channel.initialize()
            self._channels[ChannelType.WEBCHAT] = channel
            self.logger.info("[Agent] WebChat channel initialized")
    
    def _is_channel_available(self, channel: str) -> bool:
        """Check if a channel is available in current profile."""
        # All basic channels available in all profiles
        return True
    
    async def _on_message_received(self, event):
        """Handle incoming message from any channel."""
        message_data = event.payload.get("message", {})
        message = Message(
            id=message_data.get("id", str(uuid.uuid4())),
            content=message_data.get("content", ""),
            channel=ChannelType(message_data.get("channel", "webchat")),
            user_id=message_data.get("user_id", "unknown"),
            timestamp=datetime.fromisoformat(message_data.get("timestamp", datetime.utcnow().isoformat())),
            metadata=message_data.get("metadata", {}),
        )
        
        self.logger.info(f"[Agent] Message from {message.channel.value}: {message.content[:50]}...")
        
        # Audit log
        if self._audit:
            await self._audit.log_event("message_received", {
                "message_id": message.id,
                "channel": message.channel.value,
                "user_id": message.user_id,
            })
        
        # Add to batch for processing
        self._message_batch.append(message)
        
        # Start batch timer if not running
        if self._batch_timer is None or self._batch_timer.done():
            self._batch_timer = asyncio.create_task(self._process_batch_after_delay())
    
    async def _process_batch_after_delay(self):
        """Process message batch after configured delay."""
        await asyncio.sleep(self.settings.performance.message_batch_window_ms / 1000)
        await self._process_batch()
    
    async def _process_batch(self):
        """Process batched messages."""
        if not self._message_batch:
            return
        
        messages = self._message_batch[:]
        self._message_batch = []
        
        for message in messages:
            await self._process_message(message)
    
    async def _process_message(self, message: Message):
        """Process a single message."""
        correlation_id = str(uuid.uuid4())
        
        # Publish thinking event
        await self.event_bus.publish(
            EventType.AGENT_THINKING,
            {"message_id": message.id, "correlation_id": correlation_id},
            correlation_id=correlation_id,
        )
        
        # Retrieve relevant memories
        memories = []
        if self._memory:
            memories = await self._memory.retrieve_relevant(
                query=message.content,
                user_id=message.user_id,
                limit=5,
            )
        
        # Build context with memories
        context = self._build_context(message, memories)
        
        # Generate response via LLM
        response = await self._generate_response(context, message)
        
        # Store interaction in memory
        if self._memory:
            await self._memory.store(
                content=f"User: {message.content}\nAssistant: {response}",
                user_id=message.user_id,
                metadata={
                    "channel": message.channel.value,
                    "message_id": message.id,
                },
            )
        
        # Send response back to channel
        await self._send_response(message, response, correlation_id)
        
        # Publish response event
        await self.event_bus.publish(
            EventType.AGENT_RESPONSE,
            {
                "message_id": message.id,
                "response": response,
                "correlation_id": correlation_id,
            },
            correlation_id=correlation_id,
        )
    
    def _build_context(self, message: Message, memories: List[Dict]) -> str:
        """Build context for LLM from memories and message."""
        context_parts = []
        
        # Add memories if available
        if memories:
            context_parts.append("Relevant context from previous conversations:")
            for i, mem in enumerate(memories, 1):
                context_parts.append(f"{i}. {mem.get('content', '')}")
            context_parts.append("")
        
        # Add current message
        context_parts.append(f"Current message: {message.content}")
        
        return "\n".join(context_parts)
    
    async def _generate_response(self, context: str, message: Message) -> str:
        """Generate response using LLM."""
        # Lazy import for performance
        if self.settings.performance.lazy_imports:
            from utils.llm_client import LLMClient
        else:
            from utils.llm_client import LLMClient
        
        client = LLMClient(self.settings.llm)
        
        system_prompt = (
            "You are ShellCore, a helpful AI assistant. "
            "You run on any hardware from Raspberry Pi to servers. "
            "Be concise and helpful."
        )
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": context},
        ]
        
        try:
            response = await client.chat_completion(messages)
            return response
        except Exception as e:
            self.logger.error(f"[Agent] LLM error: {e}")
            return "I apologize, but I'm having trouble processing your request right now."
    
    async def _send_response(self, original_message: Message, response: str, correlation_id: str):
        """Send response back to the originating channel."""
        channel = self._channels.get(original_message.channel)
        if channel:
            await channel.send_message(
                user_id=original_message.user_id,
                content=response,
                reply_to=original_message.id,
            )
            
            # Publish sent event
            await self.event_bus.publish(
                EventType.MESSAGE_SENT,
                {
                    "original_message_id": original_message.id,
                    "channel": original_message.channel.value,
                    "correlation_id": correlation_id,
                },
                correlation_id=correlation_id,
            )
    
    async def shutdown(self):
        """Shutdown the agent and all components."""
        self.logger.info("[Agent] Shutting down...")
        self._running = False
        
        # Process any remaining messages
        if self._message_batch:
            await self._process_batch()
        
        # Shutdown channels
        for channel in self._channels.values():
            await channel.shutdown()
        self._channels.clear()
        
        # Shutdown memory
        if self._memory:
            await self._memory.shutdown()
        
        # Shutdown security components
        if self._vault:
            await self._vault.shutdown()
        if self._audit:
            await self._audit.shutdown()
        
        self._initialized = False
        self.logger.info("[Agent] Shutdown complete")
    
    def get_status(self) -> Dict[str, Any]:
        """Get current agent status."""
        import psutil
        process = psutil.Process()
        
        return {
            "initialized": self._initialized,
            "running": self._running,
            "profile": self.settings.profile.value,
            "channels": [c.value for c in self._channels.keys()],
            "memory_backend": self._memory.__class__.__name__ if self._memory else None,
            "ram_usage_mb": process.memory_info().rss / 1024 / 1024,
            "cpu_percent": process.cpu_percent(),
        }
