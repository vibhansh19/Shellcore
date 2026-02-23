"""
ShellCore SQLite Memory Backend
Lightweight keyword-based memory for NANO profile.
Uses SQLite with full-text search.
"""

import json
import logging
import sqlite3
from datetime import datetime
from typing import Any, Dict, List, Optional

import aiosqlite

from memory.base import MemoryBackend


class SQLiteMemoryBackend(MemoryBackend):
    """
    SQLite-based memory backend with keyword search.
    
    Features:
    - Full-text search using FTS5
    - Write-Ahead Logging for concurrent reads
    - Minimal memory footprint (~5MB)
    """
    
    def __init__(self, settings):
        super().__init__(settings)
        self.logger = logging.getLogger("shellcore.memory.sqlite")
        self._db_path = settings.memory.sqlite_path
        self._wal_mode = settings.memory.wal_mode
        self._db: Optional[aiosqlite.Connection] = None
    
    async def initialize(self):
        """Initialize SQLite database."""
        self.logger.info(f"[SQLite] Initializing database at {self._db_path}")
        
        # Ensure directory exists
        import os
        os.makedirs(os.path.dirname(self._db_path), exist_ok=True)
        
        # Connect to database
        self._db = await aiosqlite.connect(self._db_path)
        
        # Enable WAL mode for better concurrency
        if self._wal_mode:
            await self._db.execute("PRAGMA journal_mode=WAL")
            await self._db.execute("PRAGMA synchronous=NORMAL")
        
        # Create tables
        await self._create_tables()
        
        self._initialized = True
        self.logger.info("[SQLite] Database initialized")
    
    async def _create_tables(self):
        """Create database tables."""
        # Main memories table
        await self._db.execute("""
            CREATE TABLE IF NOT EXISTS memories (
                id TEXT PRIMARY KEY,
                content TEXT NOT NULL,
                user_id TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                metadata TEXT,
                keywords TEXT
            )
        """)
        
        # FTS5 virtual table for full-text search
        await self._db.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(
                content,
                keywords,
                content_rowid=rowid,
                content=memories
            )
        """)
        
        # Triggers to keep FTS index in sync
        await self._db.execute("""
            CREATE TRIGGER IF NOT EXISTS memories_ai AFTER INSERT ON memories BEGIN
                INSERT INTO memories_fts(rowid, content, keywords)
                VALUES (new.rowid, new.content, new.keywords);
            END
        """)
        
        await self._db.execute("""
            CREATE TRIGGER IF NOT EXISTS memories_ad AFTER DELETE ON memories BEGIN
                INSERT INTO memories_fts(memories_fts, rowid, content, keywords)
                VALUES ('delete', old.rowid, old.content, old.keywords);
            END
        """)
        
        await self._db.execute("""
            CREATE TRIGGER IF NOT EXISTS memories_au AFTER UPDATE ON memories BEGIN
                INSERT INTO memories_fts(memories_fts, rowid, content, keywords)
                VALUES ('delete', old.rowid, old.content, old.keywords);
                INSERT INTO memories_fts(rowid, content, keywords)
                VALUES (new.rowid, new.content, new.keywords);
            END
        """)
        
        # Indexes
        await self._db.execute("""
            CREATE INDEX IF NOT EXISTS idx_memories_user_id ON memories(user_id)
        """)
        await self._db.execute("""
            CREATE INDEX IF NOT EXISTS idx_memories_created_at ON memories(created_at)
        """)
        
        await self._db.commit()
    
    async def shutdown(self):
        """Shutdown database connection."""
        if self._db:
            await self._db.close()
            self._initialized = False
            self.logger.info("[SQLite] Database closed")
    
    def _extract_keywords(self, content: str) -> str:
        """Extract keywords from content for better search."""
        # Simple keyword extraction - remove common words
        common_words = {
            'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
            'of', 'with', 'by', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
            'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could',
            'should', 'may', 'might', 'must', 'shall', 'can', 'need', 'dare',
            'ought', 'used', 'rarely', 'seldom', 'hardly', 'barely', 'scarcely',
            'i', 'you', 'he', 'she', 'it', 'we', 'they', 'me', 'him', 'her',
            'us', 'them', 'my', 'your', 'his', 'her', 'its', 'our', 'their',
            'this', 'that', 'these', 'those', 'am', 'it', 'from', 'as', 'what',
        }
        
        words = content.lower().split()
        keywords = [w for w in words if w not in common_words and len(w) > 2]
        return ' '.join(keywords)
    
    async def store(self, content: str, user_id: str, metadata: Optional[Dict] = None) -> str:
        """Store a memory."""
        memory_id = f"mem_{datetime.utcnow().timestamp()}_{user_id}"
        keywords = self._extract_keywords(content)
        
        await self._db.execute(
            """
            INSERT INTO memories (id, content, user_id, metadata, keywords)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                memory_id,
                content,
                user_id,
                json.dumps(metadata) if metadata else None,
                keywords,
            )
        )
        await self._db.commit()
        
        self.logger.debug(f"[SQLite] Stored memory: {memory_id}")
        return memory_id
    
    async def retrieve(self, memory_id: str) -> Optional[Dict]:
        """Retrieve a memory by ID."""
        async with self._db.execute(
            "SELECT * FROM memories WHERE id = ?",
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
        """Retrieve memories relevant to query using FTS."""
        # Build query
        keywords = self._extract_keywords(query)
        
        if user_id:
            sql = """
                SELECT m.* FROM memories m
                JOIN memories_fts fts ON m.rowid = fts.rowid
                WHERE memories_fts MATCH ?
                AND m.user_id = ?
                ORDER BY rank
                LIMIT ?
            """
            params = (keywords, user_id, limit)
        else:
            sql = """
                SELECT m.* FROM memories m
                JOIN memories_fts fts ON m.rowid = fts.rowid
                WHERE memories_fts MATCH ?
                ORDER BY rank
                LIMIT ?
            """
            params = (keywords, limit)
        
        async with self._db.execute(sql, params) as cursor:
            rows = await cursor.fetchall()
            return [self._row_to_dict(row) for row in rows]
    
    async def delete(self, memory_id: str) -> bool:
        """Delete a memory."""
        await self._db.execute(
            "DELETE FROM memories WHERE id = ?",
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
        if user_id:
            sql = """
                SELECT * FROM memories
                WHERE content LIKE ?
                AND user_id = ?
                ORDER BY created_at DESC
                LIMIT ?
            """
            params = (f"%{query}%", user_id, limit)
        else:
            sql = """
                SELECT * FROM memories
                WHERE content LIKE ?
                ORDER BY created_at DESC
                LIMIT ?
            """
            params = (f"%{query}%", limit)
        
        async with self._db.execute(sql, params) as cursor:
            rows = await cursor.fetchall()
            return [self._row_to_dict(row) for row in rows]
    
    def _row_to_dict(self, row) -> Dict[str, Any]:
        """Convert database row to dictionary."""
        return {
            "id": row[0],
            "content": row[1],
            "user_id": row[2],
            "created_at": row[3],
            "updated_at": row[4],
            "metadata": json.loads(row[5]) if row[5] else None,
            "keywords": row[6],
        }
    
    async def get_stats(self) -> Dict[str, Any]:
        """Get memory statistics."""
        async with self._db.execute("SELECT COUNT(*) FROM memories") as cursor:
            total = (await cursor.fetchone())[0]
        
        async with self._db.execute(
            "SELECT COUNT(DISTINCT user_id) FROM memories"
        ) as cursor:
            users = (await cursor.fetchone())[0]
        
        return {
            "total_memories": total,
            "unique_users": users,
            "backend": "sqlite",
        }
