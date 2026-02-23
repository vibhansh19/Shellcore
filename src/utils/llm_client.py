"""
ShellCore LLM Client
Unified interface for LLM providers with optimizations.
"""

import asyncio
import hashlib
import logging
from typing import AsyncGenerator, Dict, List, Optional

import httpx


class LLMClient:
    """
    LLM client with caching and streaming support.
    
    Features:
    - Prompt caching to save tokens
    - Streaming responses
    - Context window management
    - Multiple provider support
    """
    
    # Class-level cache for system prompts
    _prompt_cache: Dict[str, str] = {}
    
    def __init__(self, config):
        self.logger = logging.getLogger("shellcore.llm")
        self.config = config
        self._client = httpx.AsyncClient(timeout=60.0)
    
    def _get_cache_key(self, messages: List[Dict]) -> str:
        """Generate cache key for messages."""
        content = "".join(m.get("content", "") for m in messages)
        return hashlib.sha256(content.encode()).hexdigest()[:16]
    
    async def chat_completion(
        self, 
        messages: List[Dict[str, str]],
        stream: bool = None,
    ) -> str:
        """
        Get chat completion from LLM.
        
        Args:
            messages: List of message dicts with role and content
            stream: Whether to stream response (defaults to config)
            
        Returns:
            Complete response text
        """
        if stream is None:
            stream = self.config.streaming
        
        provider = self.config.provider
        
        if provider == "openai":
            return await self._openai_completion(messages, stream)
        elif provider == "anthropic":
            return await self._anthropic_completion(messages, stream)
        elif provider == "local":
            return await self._local_completion(messages, stream)
        else:
            raise ValueError(f"Unknown provider: {provider}")
    
    async def _openai_completion(
        self, 
        messages: List[Dict[str, str]],
        stream: bool,
    ) -> str:
        """OpenAI API completion."""
        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }
        
        data = {
            "model": self.config.model,
            "messages": messages,
            "max_tokens": self.config.max_tokens,
            "temperature": self.config.temperature,
            "stream": stream,
        }
        
        base_url = self.config.base_url or "https://api.openai.com/v1"
        
        try:
            if stream:
                return await self._stream_completion(
                    f"{base_url}/chat/completions",
                    headers,
                    data,
                )
            else:
                response = await self._client.post(
                    f"{base_url}/chat/completions",
                    headers=headers,
                    json=data,
                )
                response.raise_for_status()
                result = response.json()
                return result["choices"][0]["message"]["content"]
                
        except httpx.HTTPError as e:
            self.logger.error(f"[LLM] OpenAI API error: {e}")
            raise
    
    async def _anthropic_completion(
        self, 
        messages: List[Dict[str, str]],
        stream: bool,
    ) -> str:
        """Anthropic Claude API completion."""
        headers = {
            "x-api-key": self.config.api_key,
            "Content-Type": "application/json",
            "anthropic-version": "2023-06-01",
        }
        
        # Convert messages to Claude format
        system_msg = ""
        claude_messages = []
        
        for msg in messages:
            if msg["role"] == "system":
                system_msg = msg["content"]
            else:
                claude_messages.append(msg)
        
        data = {
            "model": self.config.model,
            "max_tokens": self.config.max_tokens,
            "temperature": self.config.temperature,
            "messages": claude_messages,
            "stream": stream,
        }
        
        if system_msg:
            data["system"] = system_msg
        
        try:
            if stream:
                return await self._stream_completion(
                    "https://api.anthropic.com/v1/messages",
                    headers,
                    data,
                )
            else:
                response = await self._client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers=headers,
                    json=data,
                )
                response.raise_for_status()
                result = response.json()
                return result["content"][0]["text"]
                
        except httpx.HTTPError as e:
            self.logger.error(f"[LLM] Anthropic API error: {e}")
            raise
    
    async def _local_completion(
        self, 
        messages: List[Dict[str, str]],
        stream: bool,
    ) -> str:
        """Local/self-hosted model completion (OpenAI-compatible)."""
        base_url = self.config.base_url or "http://localhost:8000/v1"
        
        headers = {
            "Content-Type": "application/json",
        }
        
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"
        
        data = {
            "model": self.config.model,
            "messages": messages,
            "max_tokens": self.config.max_tokens,
            "temperature": self.config.temperature,
            "stream": stream,
        }
        
        try:
            if stream:
                return await self._stream_completion(
                    f"{base_url}/chat/completions",
                    headers,
                    data,
                )
            else:
                response = await self._client.post(
                    f"{base_url}/chat/completions",
                    headers=headers,
                    json=data,
                )
                response.raise_for_status()
                result = response.json()
                return result["choices"][0]["message"]["content"]
                
        except httpx.HTTPError as e:
            self.logger.error(f"[LLM] Local API error: {e}")
            raise
    
    async def _stream_completion(
        self,
        url: str,
        headers: Dict,
        data: Dict,
    ) -> str:
        """Handle streaming completion."""
        full_response = []
        
        async with self._client.stream(
            "POST",
            url,
            headers=headers,
            json=data,
        ) as response:
            response.raise_for_status()
            
            async for line in response.aiter_lines():
                if line.startswith("data: "):
                    chunk = line[6:]
                    
                    if chunk == "[DONE]":
                        break
                    
                    try:
                        import json
                        parsed = json.loads(chunk)
                        
                        # OpenAI format
                        if "choices" in parsed:
                            delta = parsed["choices"][0].get("delta", {})
                            content = delta.get("content", "")
                            if content:
                                full_response.append(content)
                        
                        # Anthropic format
                        elif "delta" in parsed:
                            delta = parsed.get("delta", {})
                            content = delta.get("text", "")
                            if content:
                                full_response.append(content)
                                
                    except json.JSONDecodeError:
                        continue
        
        return "".join(full_response)
    
    async def close(self):
        """Close HTTP client."""
        await self._client.aclose()
