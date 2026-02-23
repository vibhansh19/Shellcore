"""
ShellCore WhatsApp Channel Adapter
Uses whatsapp-web.js via Node.js subprocess.
Memory-capped Chromium for LITE profile.
"""

import asyncio
import json
import logging
import os
import subprocess
from typing import Optional

from channels.base import ChannelAdapter, ChannelType, Message


class WhatsAppChannel(ChannelAdapter):
    """
    WhatsApp channel adapter using whatsapp-web.js.
    
    Note: Requires Node.js and whatsapp-web.js to be installed.
    Memory usage: ~150MB (LITE) to ~180MB (FULL)
    """
    
    def __init__(self, config, event_bus):
        super().__init__(config, event_bus)
        self.logger = logging.getLogger("shellcore.channels.whatsapp")
        self._process: Optional[subprocess.Process] = None
        self._session_path = config.session_path or "./data/whatsapp"
        self._memory_limit_mb = config.memory_limit_mb or 150
        self._message_queue: asyncio.Queue = asyncio.Queue()
        self._reader_task: Optional[asyncio.Task] = None
        self._qr_code: Optional[str] = None
        self._authenticated = False
    
    @property
    def channel_type(self) -> ChannelType:
        return ChannelType.WHATSAPP
    
    async def initialize(self):
        """Initialize WhatsApp bridge."""
        self.logger.info("[WhatsApp] Initializing...")
        
        # Create session directory
        os.makedirs(self._session_path, exist_ok=True)
        
        # Check for Node.js bridge
        bridge_path = os.path.join(os.path.dirname(__file__), "whatsapp_bridge.js")
        if not os.path.exists(bridge_path):
            await self._create_bridge_script(bridge_path)
        
        # Start Node.js process with memory limits
        env = os.environ.copy()
        env["SESSION_PATH"] = self._session_path
        
        # Chromium args for memory limiting
        chromium_args = [
            "--single-process",  # Reduce memory footprint
            "--disable-features=site-per-process",
            "--disable-dev-shm-usage",
            "--disable-gpu",
            "--no-sandbox",
            "--disable-setuid-sandbox",
        ]
        env["CHROMIUM_ARGS"] = json.dumps(chromium_args)
        
        try:
            self._process = await asyncio.create_subprocess_exec(
                "node", bridge_path,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
                limit=self._memory_limit_mb * 1024 * 1024,  # Memory limit
            )
            
            # Start reader task
            self._reader_task = asyncio.create_task(self._read_output())
            
            # Wait for authentication
            self.logger.info("[WhatsApp] Waiting for QR code scan...")
            
            self._initialized = True
            self._running = True
            
        except FileNotFoundError:
            self.logger.error(
                "[WhatsApp] Node.js not found. "
                "Please install Node.js to use WhatsApp integration."
            )
            raise
    
    async def _create_bridge_script(self, path: str):
        """Create the Node.js bridge script for whatsapp-web.js."""
        bridge_code = '''
const { Client, LocalAuth } = require('whatsapp-web.js');
const fs = require('fs');

const sessionPath = process.env.SESSION_PATH || './whatsapp-session';
const chromiumArgs = JSON.parse(process.env.CHROMIUM_ARGS || '[]');

const client = new Client({
    authStrategy: new LocalAuth({ dataPath: sessionPath }),
    puppeteer: {
        headless: true,
        args: chromiumArgs,
    }
});

// Output JSON messages for Python to read
function sendMessage(type, data) {
    console.log(JSON.stringify({ type, data, timestamp: Date.now() }));
}

client.on('qr', (qr) => {
    sendMessage('qr', { code: qr });
});

client.on('ready', () => {
    sendMessage('ready', { status: 'authenticated' });
});

client.on('message', async (msg) => {
    // Ignore own messages
    if (msg.fromMe) return;
    
    sendMessage('message', {
        id: msg.id.id,
        content: msg.body,
        from: msg.from,
        author: msg.author,
        timestamp: msg.timestamp,
        hasMedia: msg.hasMedia,
    });
});

client.on('disconnected', (reason) => {
    sendMessage('disconnected', { reason });
    process.exit(0);
});

// Read commands from stdin
const readline = require('readline');
const rl = readline.createInterface({
    input: process.stdin,
    output: process.stdout,
    terminal: false
});

rl.on('line', async (line) => {
    try {
        const cmd = JSON.parse(line);
        
        if (cmd.type === 'send') {
            const chat = await client.getChatById(cmd.to);
            await chat.sendMessage(cmd.content);
            sendMessage('sent', { id: cmd.id, success: true });
        }
        else if (cmd.type === 'status') {
            sendMessage('status', { 
                ready: client.ready,
                info: client.info 
            });
        }
    } catch (e) {
        sendMessage('error', { error: e.message });
    }
});

client.initialize();
'''
        with open(path, 'w') as f:
            f.write(bridge_code)
        
        self.logger.info(f"[WhatsApp] Created bridge script at {path}")
    
    async def _read_output(self):
        """Read output from Node.js process."""
        while self._running and self._process:
            try:
                line = await asyncio.wait_for(
                    self._process.stdout.readline(),
                    timeout=1.0
                )
                
                if not line:
                    continue
                
                data = json.loads(line.decode().strip())
                await self._handle_bridge_message(data)
                
            except asyncio.TimeoutError:
                continue
            except json.JSONDecodeError:
                self.logger.warning(f"[WhatsApp] Invalid JSON: {line}")
            except Exception as e:
                self.logger.error(f"[WhatsApp] Reader error: {e}")
    
    async def _handle_bridge_message(self, data: dict):
        """Handle message from WhatsApp bridge."""
        msg_type = data.get("type")
        msg_data = data.get("data", {})
        
        if msg_type == "qr":
            self._qr_code = msg_data.get("code")
            self.logger.info("[WhatsApp] QR code received - please scan with your phone")
            # TODO: Expose QR code via web UI
            
        elif msg_type == "ready":
            self._authenticated = True
            self.logger.info("[WhatsApp] Authenticated and ready")
            
        elif msg_type == "message":
            message = Message(
                id=msg_data.get("id"),
                content=msg_data.get("content", ""),
                channel=ChannelType.WHATSAPP,
                user_id=msg_data.get("from"),
                metadata={
                    "author": msg_data.get("author"),
                    "has_media": msg_data.get("hasMedia"),
                },
            )
            await self.publish_message(message)
            
        elif msg_type == "disconnected":
            self.logger.warning(f"[WhatsApp] Disconnected: {msg_data.get('reason')}")
            self._authenticated = False
            
        elif msg_type == "error":
            self.logger.error(f"[WhatsApp] Bridge error: {msg_data.get('error')}")
    
    async def shutdown(self):
        """Shutdown WhatsApp bridge."""
        self.logger.info("[WhatsApp] Shutting down...")
        self._running = False
        
        if self._reader_task:
            self._reader_task.cancel()
            try:
                await self._reader_task
            except asyncio.CancelledError:
                pass
        
        if self._process:
            self._process.terminate()
            try:
                await asyncio.wait_for(self._process.wait(), timeout=5)
            except asyncio.TimeoutError:
                self._process.kill()
        
        self._initialized = False
    
    async def send_message(self, user_id: str, content: str, reply_to: Optional[str] = None) -> bool:
        """Send WhatsApp message."""
        if not self._authenticated:
            self.logger.error("[WhatsApp] Not authenticated")
            return False
        
        try:
            cmd = {
                "type": "send",
                "to": user_id,
                "content": content,
                "id": reply_to,
            }
            
            self._process.stdin.write((json.dumps(cmd) + "\\n").encode())
            await self._process.stdin.drain()
            
            return True
        except Exception as e:
            self.logger.error(f"[WhatsApp] Send error: {e}")
            return False
    
    async def receive_message(self, raw_data: dict) -> Optional[Message]:
        """Convert WhatsApp message to standardized message."""
        # Handled by bridge
        pass
    
    @property
    def is_authenticated(self) -> bool:
        """Check if WhatsApp is authenticated."""
        return self._authenticated
    
    @property
    def qr_code(self) -> Optional[str]:
        """Get current QR code for authentication."""
        return self._qr_code
