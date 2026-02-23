"""
ShellCore sqlite-vss Memory Backend
Vector similarity search using SQLite extension.
For LITE profile - same semantic search as Chroma, zero extra RAM.
"""

import json
import logging
import sqlite3
from datetime import datetime
from typing import Any, Dict, List, Optional

import aiosqlite

from memory.base import MemoryBackend


class SQLiteVSSBackend(MemoryBackend):
    """
    sqlite-vss based memory backend with vector similarity search.
    
    Features:
    - Vector embeddings for semantic search
    - Same SQLite database, no extra process
    - ~10MB RAM overhead (vs 100-150MB for Chroma)
    """
    
    def __init__(self, settings):
        super().__init__(settings)
        self.logger = logging.getLogger("shellcore.memory.sqlite_vss")
        self._db_path = settings.memory.sqlite_path
        self._wal_mode = settings.memory.wal_mode
        self._dimensions = settings.memory.vector_dimensions
        self._similarity_threshold = settings.memory.similarity_threshold
        self._db: Optional[aiosqlite.Connection] = None
        self._embedder = None
    
    async def initialize(self):
        """Initialize sqlite-vss database."""
        self.logger.info(f"[sqlite-vss] Initializing database at {self._db_path}")
        
        # Ensure directory exists
        import os
        os.makedirs(os.path.dirname(self._db_path), exist_ok=True)
        
        # Connect to database
        self._db = await aiosqlite.connect(self._db_path)
        
        # Enable WAL mode
        if self._wal_mode:
            await self._db.execute("PRAGMA journal_mode=WAL")
            await self._db.execute("PRAGMA synchronous=NORMAL")
        
        # Load sqlite-vss extension
        await self._load_vss_extension()
        
        # Create tables
        await self._create_tables()
        
        # Initialize embedder
        await self._initialize_embedder()
        
        self._initialized = True
        self.logger.info("[sqlite-vss] Database initialized")
    
    async def _load_vss_extension(self):
        """Load sqlite-vss extension."""
        try:
            # Try to load sqlite-vss
            await self._db.enable_load_extension(True)
            await self._db.load_extension("sqlite_vss")
            self.logger.info("[sqlite-vss] Extension loaded")
        except Exception as e:
            self.logger.warning(f"[sqlite-vss] Could not load extension: {e}")
            self.logger.warning("[sqlite-vss] Falling back to keyword search")
    
    async def _create_tables(self):
        """Create database tables."""
        # Main memories table with vector
        await self._db.execute(f"""
            CREATE TABLE IF NOT EXISTS memories_vss (
                id TEXT PRIMARY KEY,
                content TEXT NOT NULL,
                user_id TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                metadata TEXT,
                embedding BLOB
            )
        """)
        
        # Virtual table for vector search
        await self._db.execute(f"""
            CREATE VIRTUAL TABLE IF NOT EXISTS vss_memories USING vss0(
                embedding({self._dimensions})
            )
        """)
        
        # Indexes
        await self._db.execute("""
            CREATE INDEX IF NOT EXISTS idx_memories_vss_user_id ON memories_vss(user_id)
        """)
        await self._db.execute("""
            CREATE INDEX IF NOT EXISTS idx_memories_vss_created_at ON memories_vss(created_at)
        """)
        
        await self._db.commit()
    
    async def _initialize_embedder(self):
        """Initialize sentence transformer embedder."""
        try:
            # Lazy import for performance
            from sentence_transformers import SentenceTransformer
            
            # Use lightweight model
            model_name = "all-MiniLM-L6-v2"
            self._embedder = SentenceTransformer(model_name)
            
            self.logger.info(f"[sqlite-vss] Embedder initialized: {model_name}")
        except ImportError:
            self.logger.warning("[sqlite-vss] sentence-transformers not installed")
            self.logger.warning("[sqlite-vss] Vector search disabled, using keyword fallback")
        except Exception as e:
            self.logger.error(f"[sqlite-vss] Embedder error: {e}")
    
    def _get_embedding(self, text: str) -> List[float]:
        """Get embedding vector for text."""
        if self._embedder is None:
            return []
        
        try:
            embedding = self._embedder.encode(text, convert_to_numpy=True)
            return embedding.tolist()
        except Exception as e:
            self.logger.error(f"[sqlite-vss] Embedding error: {e}")
            return []
    
    async def shutdown(self):
        """Shutdown database connection."""
        if self._db:
            await self._db.close()
            self._initialized = False
            self.logger.info("[sqlite-vss] Database closed")
    
    async def store(self, content: str, user_id: str, metadata: Optional[Dict] = None) -> str:
        """Store a memory with vector embedding."""
        memory_id = f"mem_vss_{datetime.utcnow().timestamp()}_{user_id}"
        
        # Generate embedding
        embedding = self._get_embedding(content)
        
        # Store in main table
        await self._db.execute(
            """
            INSERT INTO memories_vss (id, content, user_id, metadata, embedding)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                memory_id,
                content,
                user_id,
                json.dumps(metadata) if metadata else None,
                json.dumps(embedding) if embedding else None,
            )
        )
        
        # Store in vss table if embedding available
        if embedding:
            try:
                await self._db.execute(
                    "INSERT INTO vss_memories(rowid, embedding) VALUES (?, ?)",
                    (memory_id, json.dumps(embedding))
                )
            except Exception as e:
                self.logger.warning(f"[sqlite-vss] VSS insert error: {e}")
        
        await self._db.commit()
        
        self.logger.debug(f"[sqlite-vss] Stored memory: {memory_id}")
        return memory_id
    
    async def retrieve(self, memory_id: str) -> Optional[Dict]:
        """Retrieve a memory by ID."""
        async with self._db.execute(
            "SELECT * FROM memories_vss WHERE id = ?",
            (memory_id,)
        ) as cursor:
            row = await cursor.fetchone()
            
            if row:
                return self._row_to_dict(row)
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
            # Fallback to keyword search
            return await self._keyword_search(query, user_id, limit)
        
        try:
            # Vector similarity search
            if user_id:
                sql = """
                    SELECT m.*, v.distance
                    FROM memories_vss m
                    JOIN vss_memories v ON m.id = v.rowid
                    WHERE vss_search(v.embedding, ?)
                    AND m.user_id = ?
                    AND v.distance < ?
                    ORDER BY v.distance
                    LIMIT ?
                """
                params = (json.dumps(query_embedding), user_id, 1 - self._similarity_threshold, limit)
            else:
                sql = """
                    SELECT m.*, v.distance
                    FROM memories_vss m
                    JOIN vss_memories v ON m.id = v.rowid
                    WHERE vss_search(v.embedding, ?)
                    AND v.distance < ?
                    ORDER BY v.distance
                    LIMIT ?
                """
                params = (json.dumps(query_embedding), 1 - self._similarity_threshold, limit)
            
            async with self._db.execute(sql, params) as cursor:
                rows = await cursor.fetchall()
                results = [self._row_to_dict(row) for row in rows]
                
                if results:
                    return results
        except Exception as e:
            self.logger.warning(f"[sqlite-vss] Vector search error: {e}")
        
        # Fallback to keyword search
        return await self._keyword_search(query, user_id, limit)
    
    async def _keyword_search(
        self, 
        query: str, 
        user_id: Optional[str] = None, 
        limit: int = 5
    ) -> List[Dict]:
        """Fallback keyword search."""
        if user_id:
            sql = """
                SELECT * FROM memories_vss
                WHERE content LIKE ?
                AND user_id = ?
                ORDER BY created_at DESC
                LIMIT ?
            """
            params = (f"%{query}%", user_id, limit)
        else:
            sql = """
                SELECT * FROM memories_vss
                WHERE content LIKE ?
                ORDER BY created_at DESC
                LIMIT ?
            """
            params = (f"%{query}%", limit)
        
        async with self._db.execute(sql, params) as cursor:
            rows = await cursor.fetchall()
            return [self._row_to_dict(row) for row in rows]
    
    async def delete(self, memory_id: str) -> bool:
        """Delete a memory."""
        await self._db.execute(
            "DELETE FROM vss_memories WHERE rowid = ?",
            (memory_id,)
        )
        await self._db.execute(
            "DELETE FROM memories_vss WHERE id = ?",
            (memory_id,)
        )
        await self._db.commit()
        
        return True
    
    async def search(
        self, 
        query: str, 
        user_id: Optional[str] = None,
        limit: int = 10
    ) -> List[Dict]:
        """Search memories by keyword."""
        return await self._keyword_search(query, user_id, limit)
    
    def _row_to_dict(self, row) -> Dict[str, Any]:
        """Convert database row to dictionary."""
        return {
            "id": row[0],
            "content": row[1],
            "user_id": row[2],
            "created_at": row[3],
            "updated_at": row[4],
            "metadata": json.loads(row[5]) if row[5] else None,
            "embedding": json.loads(row[6]) if row[6] else None,
        }
    
    async def get_stats(self) -> Dict[str, Any]:
        """Get memory statistics."""
        async with self._db.execute("SELECT COUNT(*) FROM memories_vss") as cursor:
            total = (await cursor.fetchone())[0]
        
        async with self._db.execute(
            "SELECT COUNT(DISTINCT user_id) FROM memories_vss"
        ) as cursor:
            users = (await cursor.fetchone())[0]
        
        return {
            "total_memories": total,
            "unique_users": users,
            "backend": "sqlite-vss",
            "dimensions": self._dimensions,
            "has_embedder": self._embedder is not None,
        }
