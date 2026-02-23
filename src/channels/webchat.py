"""
ShellCore WebChat Channel Adapter
Built-in web chat interface via WebSocket.
"""

import asyncio
import json
import logging
from typing import Dict, Optional, Set
from datetime import datetime

from fastapi import WebSocket, WebSocketDisconnect

from channels.base import ChannelAdapter, ChannelType, Message


class WebChatChannel(ChannelAdapter):
    """WebSocket-based web chat channel."""
    
    def __init__(self, config, event_bus):
        super().__init__(config, event_bus)
        self.logger = logging.getLogger("shellcore.channels.webchat")
        self._connections: Dict[str, WebSocket] = {}
        self._user_sessions: Dict[str, str] = {}  # user_id -> session_id
        self._message_history: list = []
        self._max_history = 100
    
    @property
    def channel_type(self) -> ChannelType:
        return ChannelType.WEBCHAT
    
    async def initialize(self):
        """Initialize WebChat channel."""
        self.logger.info("[WebChat] Initializing...")
        self._initialized = True
        self._running = True
    
    async def shutdown(self):
        """Shutdown WebChat channel."""
        self.logger.info("[WebChat] Shutting down...")
        
        # Close all connections
        for session_id, ws in list(self._connections.items()):
            try:
                await ws.close()
            except Exception:
                pass
        
        self._connections.clear()
        self._user_sessions.clear()
        self._running = False
        self._initialized = False
    
    async def connect(self, websocket: WebSocket, user_id: str = "anonymous"):
        """Handle new WebSocket connection."""
        await websocket.accept()
        
        session_id = f"{user_id}_{datetime.utcnow().timestamp()}"
        self._connections[session_id] = websocket
        self._user_sessions[user_id] = session_id
        
        self.logger.info(f"[WebChat] Client connected: {session_id}")
        
        # Send welcome message
        await websocket.send_json({
            "type": "system",
            "content": "Connected to ShellCore. Type a message to start chatting!",
        })
        
        # Send message history
        if self._message_history:
            await websocket.send_json({
                "type": "history",
                "messages": self._message_history[-20:],  # Last 20 messages
            })
        
        # Start listening for messages
        try:
            while self._running:
                data = await websocket.receive_text()
                await self._handle_message(session_id, user_id, data)
        except WebSocketDisconnect:
            self.logger.info(f"[WebChat] Client disconnected: {session_id}")
        finally:
            await self.disconnect(session_id)
    
    async def disconnect(self, session_id: str):
        """Handle WebSocket disconnection."""
        if session_id in self._connections:
            del self._connections[session_id]
        
        # Clean up user session
        for user_id, sid in list(self._user_sessions.items()):
            if sid == session_id:
                del self._user_sessions[user_id]
                break
    
    async def _handle_message(self, session_id: str, user_id: str, data: str):
        """Handle incoming WebSocket message."""
        try:
            parsed = json.loads(data)
            msg_type = parsed.get("type", "message")
            content = parsed.get("content", "")
            
            if msg_type == "message" and content:
                message = Message(
                    id=f"web_{datetime.utcnow().timestamp()}",
                    content=content,
                    channel=ChannelType.WEBCHAT,
                    user_id=user_id,
                    metadata={"session_id": session_id},
                )
                
                # Store in history
                self._message_history.append({
                    "id": message.id,
                    "content": message.content,
                    "user_id": message.user_id,
                    "timestamp": message.timestamp.isoformat(),
                    "from_user": True,
                })
                
                # Trim history
                if len(self._message_history) > self._max_history:
                    self._message_history = self._message_history[-self._max_history:]
                
                await self.publish_message(message)
                
        except json.JSONDecodeError:
            self.logger.warning(f"[WebChat] Invalid JSON from {session_id}")
        except Exception as e:
            self.logger.error(f"[WebChat] Handle error: {e}")
    
    async def send_message(self, user_id: str, content: str, reply_to: Optional[str] = None) -> bool:
        """Send message to web client."""
        session_id = self._user_sessions.get(user_id)
        
        if not session_id:
            # Try to find any connection for this user
            for sid, ws in self._connections.items():
                if sid.startswith(f"{user_id}_"):
                    session_id = sid
                    break
        
        if not session_id:
            self.logger.warning(f"[WebChat] No connection for user: {user_id}")
            return False
        
        websocket = self._connections.get(session_id)
        if not websocket:
            return False
        
        try:
            message_data = {
                "type": "message",
                "content": content,
                "timestamp": datetime.utcnow().isoformat(),
                "reply_to": reply_to,
            }
            
            await websocket.send_json(message_data)
            
            # Store in history
            self._message_history.append({
                "content": content,
                "timestamp": message_data["timestamp"],
                "from_user": False,
            })
            
            return True
        except Exception as e:
            self.logger.error(f"[WebChat] Send error: {e}")
            return False
    
    async def receive_message(self, raw_data: dict) -> Optional[Message]:
        """Convert web message to standardized message."""
        # Handled by WebSocket handler
        pass
    
    async def broadcast(self, content: str):
        """Broadcast message to all connected clients."""
        disconnected = []
        
        for session_id, ws in self._connections.items():
            try:
                await ws.send_json({
                    "type": "broadcast",
                    "content": content,
                    "timestamp": datetime.utcnow().isoformat(),
                })
            except Exception:
                disconnected.append(session_id)
        
        # Clean up disconnected clients
        for session_id in disconnected:
            await self.disconnect(session_id)
    
    def get_connection_count(self) -> int:
        """Get number of active connections."""
        return len(self._connections)
