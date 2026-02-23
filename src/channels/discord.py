"""
ShellCore Discord Channel Adapter
Low CPU cost adapter for Discord.
"""

import asyncio
import logging
from typing import Optional

import discord
from discord.ext import commands

from channels.base import ChannelAdapter, ChannelType, Message


class DiscordBot(commands.Bot):
    """Custom Discord bot for ShellCore."""
    
    def __init__(self, channel_adapter, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.channel_adapter = channel_adapter
    
    async def setup_hook(self):
        """Setup hook called before login."""
        pass


class DiscordChannel(ChannelAdapter):
    """Discord channel adapter using discord.py."""
    
    def __init__(self, config, event_bus):
        super().__init__(config, event_bus)
        self.logger = logging.getLogger("shellcore.channels.discord")
        self._bot: Optional[DiscordBot] = None
        self._bot_token = config.bot_token
        self._ready_event = asyncio.Event()
    
    @property
    def channel_type(self) -> ChannelType:
        return ChannelType.DISCORD
    
    async def initialize(self):
        """Initialize Discord bot."""
        if not self._bot_token:
            raise ValueError("Discord bot token not configured")
        
        self.logger.info("[Discord] Initializing bot...")
        
        # Create bot with minimal intents for low resource usage
        intents = discord.Intents.default()
        intents.message_content = True
        intents.dm_messages = True
        
        self._bot = DiscordBot(
            channel_adapter=self,
            command_prefix="!",
            intents=intents,
            help_command=None,  # Disable default help to save resources
        )
        
        # Register event handlers
        @self._bot.event
        async def on_ready():
            self.logger.info(f"[Discord] Logged in as {self._bot.user}")
            self._ready_event.set()
        
        @self._bot.event
        async def on_message(message: discord.Message):
            # Ignore own messages
            if message.author == self._bot.user:
                return
            
            # Handle commands
            await self._bot.process_commands(message)
            
            # Handle direct messages and mentions
            if isinstance(message.channel, discord.DMChannel) or self._bot.user.mentioned_in(message):
                await self._handle_message(message)
        
        # Add commands
        @self._bot.command(name="status")
        async def cmd_status(ctx: commands.Context):
            """Show system status."""
            import psutil
            mem = psutil.virtual_memory()
            
            embed = discord.Embed(
                title="System Status 📊",
                description="ShellCore is running smoothly!",
                color=discord.Color.green(),
            )
            embed.add_field(name="RAM Usage", value=f"{mem.percent}%", inline=True)
            embed.add_field(name="Available", value=f"{mem.available / 1024 / 1024:.0f} MB", inline=True)
            embed.add_field(name="CPU", value=f"{psutil.cpu_percent()}%", inline=True)
            
            await ctx.send(embed=embed)
        
        @self._bot.command(name="help")
        async def cmd_help(ctx: commands.Context):
            """Show help."""
            embed = discord.Embed(
                title="ShellCore Help",
                description="Your AI. Your Rules. Zero Complexity.",
                color=discord.Color.blue(),
            )
            embed.add_field(
                name="Commands",
                value="`!status` - Check system status\n`!help` - Show this help",
                inline=False,
            )
            embed.add_field(
                name="Chat with me",
                value="DM me or mention me in a channel!",
                inline=False,
            )
            await ctx.send(embed=embed)
        
        # Start bot in background
        asyncio.create_task(self._start_bot())
        
        # Wait for ready
        await asyncio.wait_for(self._ready_event.wait(), timeout=30)
        
        self._initialized = True
        self._running = True
    
    async def _start_bot(self):
        """Start the Discord bot."""
        try:
            await self._bot.start(self._bot_token)
        except Exception as e:
            self.logger.error(f"[Discord] Bot error: {e}")
    
    async def _handle_message(self, discord_message: discord.Message):
        """Handle incoming Discord message."""
        # Clean content (remove bot mention)
        content = discord_message.content
        for mention in discord_message.mentions:
            content = content.replace(f"<@{mention.id}>", "").replace(f"<@!{mention.id}>", "")
        content = content.strip()
        
        if not content:
            return
        
        message = Message(
            id=str(discord_message.id),
            content=content,
            channel=ChannelType.DISCORD,
            user_id=str(discord_message.author.id),
            metadata={
                "username": discord_message.author.name,
                "guild_id": str(discord_message.guild.id) if discord_message.guild else None,
                "channel_id": str(discord_message.channel.id),
            },
        )
        
        await self.publish_message(message)
    
    async def shutdown(self):
        """Shutdown Discord bot."""
        if self._bot:
            self.logger.info("[Discord] Shutting down...")
            await self._bot.close()
            self._running = False
            self._initialized = False
    
    async def send_message(self, user_id: str, content: str, reply_to: Optional[str] = None) -> bool:
        """Send message to Discord user or channel."""
        try:
            # Try to get channel first
            channel = self._bot.get_channel(int(user_id))
            
            if channel:
                # It's a channel ID
                await channel.send(content)
            else:
                # Try as user ID - send DM
                user = await self._bot.fetch_user(int(user_id))
                if user:
                    await user.send(content)
            
            return True
        except Exception as e:
            self.logger.error(f"[Discord] Send error: {e}")
            return False
    
    async def receive_message(self, raw_data: dict) -> Optional[Message]:
        """Convert Discord message to standardized message."""
        # Handled by on_message event
        pass
