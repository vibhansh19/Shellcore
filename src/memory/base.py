"""
ShellCore Memory Backends - Base Classes
Unified interface for memory storage and retrieval.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class MemoryBackend(ABC):
    """Abstract base class for memory backends."""
    
    def __init__(self, settings):
        self.settings = settings
        self._initialized = False
    
    @abstractmethod
    async def initialize(self):
        """Initialize the memory backend."""
        pass
    
    @abstractmethod
    async def shutdown(self):
        """Shutdown the memory backend."""
        pass
    
    @abstractmethod
    async def store(self, content: str, user_id: str, metadata: Optional[Dict] = None) -> str:
        """
        Store a memory.
        
        Args:
            content: The memory content
            user_id: User identifier
            metadata: Optional metadata
            
        Returns:
            Memory ID
        """
        pass
    
    @abstractmethod
    async def retrieve(self, memory_id: str) -> Optional[Dict]:
        """
        Retrieve a memory by ID.
        
        Args:
            memory_id: Memory identifier
            
        Returns:
            Memory data or None
        """
        pass
    
    @abstractmethod
    async def retrieve_relevant(
        self, 
        query: str, 
        user_id: Optional[str] = None, 
        limit: int = 5
    ) -> List[Dict]:
        """
        Retrieve memories relevant to a query.
        
        Args:
            query: Search query
            user_id: Optional user filter
            limit: Maximum results
            
        Returns:
            List of relevant memories
        """
        pass
    
    @abstractmethod
    async def delete(self, memory_id: str) -> bool:
        """
        Delete a memory.
        
        Args:
            memory_id: Memory identifier
            
        Returns:
            True if deleted
        """
        pass
    
    @abstractmethod
    async def search(
        self, 
        query: str, 
        user_id: Optional[str] = None,
        limit: int = 10
    ) -> List[Dict]:
        """
        Search memories by keyword.
        
        Args:
            query: Search query
            user_id: Optional user filter
            limit: Maximum results
            
        Returns:
            List of matching memories
        """
        pass
