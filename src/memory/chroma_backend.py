"""
ShellCore Chroma Memory Backend
Full semantic vector search for FULL profile.
"""

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from memory.base import MemoryBackend


class ChromaMemoryBackend(MemoryBackend):
    """
    ChromaDB-based memory backend with full semantic search.
    
    Features:
    - Full vector similarity search
    - Persistent storage
    - Collection management
    - ~150MB RAM usage
    """
    
    def __init__(self, settings):
        super().__init__(settings)
        self.logger = logging.getLogger("shellcore.memory.chroma")
        self._client = None
        self._collection = None
        self._dimensions = settings.memory.vector_dimensions
        self._similarity_threshold = settings.memory.similarity_threshold
        self._embedder = None
    
    async def initialize(self):
        """Initialize Chroma client."""
        self.logger.info("[Chroma] Initializing...")
        
        try:
            import chromadb
            from chromadb.config import Settings as ChromaSettings
            
            # Create client with persistent storage
            self._client = chromadb.Client(
                ChromaSettings(
                    chroma_db_dir="./data/chroma",
                    chroma_anonymized_telemetry=False,
                )
            )
            
            # Get or create collection
            self._collection = self._client.get_or_create_collection(
                name="shellcore_memories",
                metadata={"hnsw:space": "cosine"},
            )
            
            # Initialize embedder
            await self._initialize_embedder()
            
            self._initialized = True
            self.logger.info("[Chroma] Initialized successfully")
            
        except ImportError:
            self.logger.error("[Chroma] chromadb not installed")
            raise
        except Exception as e:
            self.logger.error(f"[Chroma] Initialization error: {e}")
            raise
    
    async def _initialize_embedder(self):
        """Initialize sentence transformer embedder."""
        try:
            from sentence_transformers import SentenceTransformer
            
            model_name = "all-MiniLM-L6-v2"
            self._embedder = SentenceTransformer(model_name)
            
            self.logger.info(f"[Chroma] Embedder initialized: {model_name}")
        except ImportError:
            self.logger.error("[Chroma] sentence-transformers not installed")
            raise
        except Exception as e:
            self.logger.error(f"[Chroma] Embedder error: {e}")
            raise
    
    def _get_embedding(self, text: str) -> List[float]:
        """Get embedding vector for text."""
        if self._embedder is None:
            return []
        
        try:
            embedding = self._embedder.encode(text, convert_to_numpy=True)
            return embedding.tolist()
        except Exception as e:
            self.logger.error(f"[Chroma] Embedding error: {e}")
            return []
    
    async def shutdown(self):
        """Shutdown Chroma client."""
        if self._client:
            # Chroma persists automatically
            self._initialized = False
            self.logger.info("[Chroma] Shutdown complete")
    
    async def store(self, content: str, user_id: str, metadata: Optional[Dict] = None) -> str:
        """Store a memory with vector embedding."""
        memory_id = f"mem_chroma_{datetime.utcnow().timestamp()}_{user_id}"
        
        # Generate embedding
        embedding = self._get_embedding(content)
        
        if not embedding:
            raise RuntimeError("Failed to generate embedding")
        
        # Prepare metadata
        doc_metadata = {
            "user_id": user_id,
            "created_at": datetime.utcnow().isoformat(),
        }
        if metadata:
            # Chroma only accepts simple types
            for key, value in metadata.items():
                if isinstance(value, (str, int, float, bool)):
                    doc_metadata[key] = value
        
        # Add to collection
        self._collection.add(
            ids=[memory_id],
            embeddings=[embedding],
            documents=[content],
            metadatas=[doc_metadata],
        )
        
        self.logger.debug(f"[Chroma] Stored memory: {memory_id}")
        return memory_id
    
    async def retrieve(self, memory_id: str) -> Optional[Dict]:
        """Retrieve a memory by ID."""
        try:
            result = self._collection.get(
                ids=[memory_id],
                include=["documents", "metadatas"],
            )
            
            if result and result["ids"]:
                return {
                    "id": result["ids"][0],
                    "content": result["documents"][0],
                    "metadata": result["metadatas"][0],
                }
            return None
        except Exception as e:
            self.logger.error(f"[Chroma] Retrieve error: {e}")
            return None
    
    async def retrieve_relevant(
        self, 
        query: str, 
        user_id: Optional[str] = None, 
        limit: int = 5
    ) -> List[Dict]:
        """Retrieve memories relevant to query using vector similarity."""
        # Get query embedding
        query_embedding = self._get_embedding(query)
        
        if not query_embedding:
            return []
        
        # Build filter
        where_filter = None
        if user_id:
            where_filter = {"user_id": user_id}
        
        try:
            # Query collection
            results = self._collection.query(
                query_embeddings=[query_embedding],
                n_results=limit,
                where=where_filter,
                include=["documents", "metadatas", "distances"],
            )
            
            # Format results
            memories = []
            if results["ids"] and results["ids"][0]:
                for i, memory_id in enumerate(results["ids"][0]):
                    distance = results["distances"][0][i]
                    similarity = 1 - distance
                    
                    # Filter by similarity threshold
                    if similarity >= self._similarity_threshold:
                        memories.append({
                            "id": memory_id,
                            "content": results["documents"][0][i],
                            "metadata": results["metadatas"][0][i],
                            "similarity": similarity,
                        })
            
            return memories
            
        except Exception as e:
            self.logger.error(f"[Chroma] Query error: {e}")
            return []
    
    async def delete(self, memory_id: str) -> bool:
        """Delete a memory."""
        try:
            self._collection.delete(ids=[memory_id])
            return True
        except Exception as e:
            self.logger.error(f"[Chroma] Delete error: {e}")
            return False
    
    async def search(
        self, 
        query: str, 
        user_id: Optional[str] = None,
        limit: int = 10
    ) -> List[Dict]:
        """Search memories by keyword (uses vector search)."""
        return await self.retrieve_relevant(query, user_id, limit)
    
    async def get_stats(self) -> Dict[str, Any]:
        """Get memory statistics."""
        try:
            count = self._collection.count()
            
            return {
                "total_memories": count,
                "backend": "chroma",
                "dimensions": self._dimensions,
            }
        except Exception as e:
            self.logger.error(f"[Chroma] Stats error: {e}")
            return {
                "total_memories": 0,
                "backend": "chroma",
                "error": str(e),
            }
