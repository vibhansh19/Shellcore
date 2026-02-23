"""
ShellCore Event Bus Module
Profile-aware event bus: asyncio.Queue (NANO) or Redis Streams (LITE/FULL)
"""

import asyncio
import json
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Set
from enum import Enum


class EventType(str, Enum):
    """Event types for ShellCore."""
    MESSAGE_RECEIVED = "message.received"
    MESSAGE_SENT = "message.sent"
    AGENT_THINKING = "agent.thinking"
    AGENT_RESPONSE = "agent.response"
    MEMORY_STORED = "memory.stored"
    MEMORY_RETRIEVED = "memory.retrieved"
    PLUGIN_EXECUTED = "plugin.executed"
    SYSTEM_STATUS = "system.status"
    AUDIT_LOG = "audit.log"


@dataclass
class Event:
    """Event data structure."""
    type: EventType
    payload: Dict[str, Any]
    timestamp: str
    source: str
    correlation_id: Optional[str] = None
    
    def to_json(self) -> str:
        """Convert event to JSON string."""
        return json.dumps({
            "type": self.type.value,
            "payload": self.payload,
            "timestamp": self.timestamp,
            "source": self.source,
            "correlation_id": self.correlation_id,
        })
    
    @classmethod
    def from_json(cls, data: str) -> "Event":
        """Create event from JSON string."""
        parsed = json.loads(data)
        return cls(
            type=EventType(parsed["type"]),
            payload=parsed["payload"],
            timestamp=parsed["timestamp"],
            source=parsed["source"],
            correlation_id=parsed.get("correlation_id"),
        )


class EventBusBackend(ABC):
    """Abstract event bus backend."""
    
    @abstractmethod
    async def start(self):
        """Start the backend."""
        pass
    
    @abstractmethod
    async def stop(self):
        """Stop the backend."""
        pass
    
    @abstractmethod
    async def publish(self, event: Event) -> bool:
        """Publish an event."""
        pass
    
    @abstractmethod
    async def subscribe(self, event_type: EventType, handler: Callable[[Event], None]):
        """Subscribe to an event type."""
        pass
    
    @abstractmethod
    async def unsubscribe(self, event_type: EventType, handler: Callable[[Event], None]):
        """Unsubscribe from an event type."""
        pass


class AsyncioQueueBackend(EventBusBackend):
    """
    In-process asyncio.Queue backend for NANO profile.
    Zero extra memory, handles hundreds of messages/second.
    """
    
    def __init__(self):
        self.logger = logging.getLogger("shellcore.event_bus.asyncio")
        self._queue: asyncio.Queue = asyncio.Queue()
        self._subscribers: Dict[EventType, Set[Callable]] = {}
        self._running = False
        self._processor_task: Optional[asyncio.Task] = None
    
    async def start(self):
        """Start the queue processor."""
        self._running = True
        self._processor_task = asyncio.create_task(self._process_events())
        self.logger.info("[EventBus] asyncio.Queue backend started")
    
    async def stop(self):
        """Stop the queue processor."""
        self._running = False
        if self._processor_task:
            self._processor_task.cancel()
            try:
                await self._processor_task
            except asyncio.CancelledError:
                pass
        self.logger.info("[EventBus] asyncio.Queue backend stopped")
    
    async def _process_events(self):
        """Background task to process events from queue."""
        while self._running:
            try:
                event = await asyncio.wait_for(self._queue.get(), timeout=1.0)
                await self._dispatch(event)
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                self.logger.error(f"[EventBus] Error processing event: {e}")
    
    async def _dispatch(self, event: Event):
        """Dispatch event to subscribers."""
        handlers = self._subscribers.get(event.type, set())
        for handler in handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    asyncio.create_task(handler(event))
                else:
                    handler(event)
            except Exception as e:
                self.logger.error(f"[EventBus] Handler error: {e}")
    
    async def publish(self, event: Event) -> bool:
        """Publish event to queue."""
        await self._queue.put(event)
        return True
    
    async def subscribe(self, event_type: EventType, handler: Callable[[Event], None]):
        """Subscribe to event type."""
        if event_type not in self._subscribers:
            self._subscribers[event_type] = set()
        self._subscribers[event_type].add(handler)
        self.logger.debug(f"[EventBus] Subscribed to {event_type.value}")
    
    async def unsubscribe(self, event_type: EventType, handler: Callable[[Event], None]):
        """Unsubscribe from event type."""
        if event_type in self._subscribers:
            self._subscribers[event_type].discard(handler)


class RedisBackend(EventBusBackend):
    """
    Redis Streams backend for LITE/FULL profiles.
    Enables multi-agent messaging and persistence.
    """
    
    def __init__(self, host: str = "localhost", port: int = 6379, db: int = 0):
        self.logger = logging.getLogger("shellcore.event_bus.redis")
        self.host = host
        self.port = port
        self.db = db
        self._redis = None
        self._subscribers: Dict[EventType, Set[Callable]] = {}
        self._running = False
        self._listener_task: Optional[asyncio.Task] = None
    
    async def start(self):
        """Start Redis connection."""
        try:
            import redis.asyncio as aioredis
            self._redis = aioredis.Redis(
                host=self.host,
                port=self.port,
                db=self.db,
                decode_responses=True,
            )
            await self._redis.ping()
            self._running = True
            self._listener_task = asyncio.create_task(self._listen())
            self.logger.info("[EventBus] Redis backend started")
        except ImportError:
            self.logger.error("[EventBus] redis package not installed")
            raise
        except Exception as e:
            self.logger.error(f"[EventBus] Redis connection failed: {e}")
            raise
    
    async def stop(self):
        """Stop Redis connection."""
        self._running = False
        if self._listener_task:
            self._listener_task.cancel()
            try:
                await self._listener_task
            except asyncio.CancelledError:
                pass
        if self._redis:
            await self._redis.close()
        self.logger.info("[EventBus] Redis backend stopped")
    
    async def _listen(self):
        """Listen for events from Redis."""
        import redis.asyncio as aioredis
        
        pubsub = self._redis.pubsub()
        await pubsub.subscribe(*[et.value for et in self._subscribers.keys()])
        
        async for message in pubsub.listen():
            if not self._running:
                break
            if message["type"] == "message":
                try:
                    event = Event.from_json(message["data"])
                    await self._dispatch(event)
                except Exception as e:
                    self.logger.error(f"[EventBus] Error handling message: {e}")
    
    async def _dispatch(self, event: Event):
        """Dispatch event to subscribers."""
        handlers = self._subscribers.get(event.type, set())
        for handler in handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    asyncio.create_task(handler(event))
                else:
                    handler(event)
            except Exception as e:
                self.logger.error(f"[EventBus] Handler error: {e}")
    
    async def publish(self, event: Event) -> bool:
        """Publish event to Redis."""
        try:
            await self._redis.publish(event.type.value, event.to_json())
            return True
        except Exception as e:
            self.logger.error(f"[EventBus] Publish error: {e}")
            return False
    
    async def subscribe(self, event_type: EventType, handler: Callable[[Event], None]):
        """Subscribe to event type."""
        if event_type not in self._subscribers:
            self._subscribers[event_type] = set()
        self._subscribers[event_type].add(handler)
        
        if self._redis:
            pubsub = self._redis.pubsub()
            await pubsub.subscribe(event_type.value)
        
        self.logger.debug(f"[EventBus] Subscribed to {event_type.value}")
    
    async def unsubscribe(self, event_type: EventType, handler: Callable[[Event], None]):
        """Unsubscribe from event type."""
        if event_type in self._subscribers:
            self._subscribers[event_type].discard(handler)


class EventBus:
    """
    Profile-aware event bus.
    Automatically selects backend based on profile.
    """
    
    def __init__(self, settings):
        self.settings = settings
        self.logger = logging.getLogger("shellcore.event_bus")
        self._backend: Optional[EventBusBackend] = None
    
    async def start(self):
        """Start the event bus with appropriate backend."""
        event_bus_type = self.settings.event_bus.type
        
        if event_bus_type == "asyncio":
            self._backend = AsyncioQueueBackend()
            self.logger.info("[EventBus] Using asyncio.Queue backend")
        
        elif event_bus_type == "redis":
            self._backend = RedisBackend(
                host=self.settings.event_bus.redis_host,
                port=self.settings.event_bus.redis_port,
                db=self.settings.event_bus.redis_db,
            )
            self.logger.info("[EventBus] Using Redis backend")
        
        else:
            # Auto-select based on profile
            if self.settings.profile.value == "nano":
                self._backend = AsyncioQueueBackend()
                self.logger.info("[EventBus] Auto-selected asyncio.Queue backend")
            else:
                try:
                    self._backend = RedisBackend(
                        host=self.settings.event_bus.redis_host,
                        port=self.settings.event_bus.redis_port,
                        db=self.settings.event_bus.redis_db,
                    )
                    self.logger.info("[EventBus] Auto-selected Redis backend")
                except Exception:
                    self.logger.warning("[EventBus] Redis unavailable, falling back to asyncio.Queue")
                    self._backend = AsyncioQueueBackend()
        
        await self._backend.start()
    
    async def stop(self):
        """Stop the event bus."""
        if self._backend:
            await self._backend.stop()
    
    async def publish(self, event_type: EventType, payload: Dict[str, Any], 
                      source: str = "shellcore", correlation_id: Optional[str] = None) -> bool:
        """Publish an event."""
        if not self._backend:
            self.logger.error("[EventBus] Not started")
            return False
        
        event = Event(
            type=event_type,
            payload=payload,
            timestamp=datetime.utcnow().isoformat(),
            source=source,
            correlation_id=correlation_id,
        )
        
        return await self._backend.publish(event)
    
    async def subscribe(self, event_type: EventType, handler: Callable[[Event], None]):
        """Subscribe to an event type."""
        if not self._backend:
            self.logger.error("[EventBus] Not started")
            return
        
        await self._backend.subscribe(event_type, handler)
    
    async def unsubscribe(self, event_type: EventType, handler: Callable[[Event], None]):
        """Unsubscribe from an event type."""
        if self._backend:
            await self._backend.unsubscribe(event_type, handler)
