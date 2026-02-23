"""
ShellCore Audit Logger
Append-only audit logs for security and compliance.
"""

import json
import logging
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import aiosqlite


class AuditLogger:
    """
    Append-only audit logger using SQLite.
    
    Features:
    - Tamper-evident append-only logs
    - Automatic retention policy
    - Query and export capabilities
    """
    
    def __init__(self, settings):
        self.logger = logging.getLogger("shellcore.security.audit")
        self._db_path = settings.security.audit_path
        self._retention_days = settings.security.audit_retention_days
        self._db: Optional[aiosqlite.Connection] = None
        self._initialized = False
    
    async def initialize(self):
        """Initialize audit database."""
        self.logger.info("[Audit] Initializing...")
        
        # Ensure directory exists
        Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        
        # Connect to database
        self._db = await aiosqlite.connect(self._db_path)
        
        # Enable WAL mode
        await self._db.execute("PRAGMA journal_mode=WAL")
        
        # Create table
        await self._create_table()
        
        self._initialized = True
        self.logger.info("[Audit] Initialized")
    
    async def _create_table(self):
        """Create audit log table."""
        await self._db.execute("""
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                event_type TEXT NOT NULL,
                event_data TEXT,
                user_id TEXT,
                source_ip TEXT,
                correlation_id TEXT,
                hash_chain TEXT
            )
        """)
        
        # Indexes for common queries
        await self._db.execute("""
            CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_log(timestamp)
        """)
        await self._db.execute("""
            CREATE INDEX IF NOT EXISTS idx_audit_event_type ON audit_log(event_type)
        """)
        await self._db.execute("""
            CREATE INDEX IF NOT EXISTS idx_audit_user_id ON audit_log(user_id)
        """)
        await self._db.execute("""
            CREATE INDEX IF NOT EXISTS idx_audit_correlation ON audit_log(correlation_id)
        """)
        
        await self._db.commit()
    
    async def log_event(
        self,
        event_type: str,
        event_data: Dict[str, Any],
        user_id: Optional[str] = None,
        source_ip: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> int:
        """
        Log an audit event.
        
        Args:
            event_type: Type of event
            event_data: Event details
            user_id: Optional user identifier
            source_ip: Optional source IP
            correlation_id: Optional correlation ID
            
        Returns:
            Event ID
        """
        if not self._initialized:
            raise RuntimeError("Audit logger not initialized")
        
        # Calculate hash chain (simple implementation)
        prev_hash = await self._get_last_hash()
        data_string = f"{event_type}:{json.dumps(event_data, sort_keys=True)}:{prev_hash}"
        hash_chain = self._calculate_hash(data_string)
        
        await self._db.execute(
            """
            INSERT INTO audit_log 
            (event_type, event_data, user_id, source_ip, correlation_id, hash_chain)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                event_type,
                json.dumps(event_data),
                user_id,
                source_ip,
                correlation_id,
                hash_chain,
            )
        )
        await self._db.commit()
        
        # Get last row id
        async with self._db.execute("SELECT last_insert_rowid()") as cursor:
            event_id = (await cursor.fetchone())[0]
        
        self.logger.debug(f"[Audit] Logged event: {event_type} (ID: {event_id})")
        return event_id
    
    async def _get_last_hash(self) -> str:
        """Get the hash of the last audit entry."""
        async with self._db.execute(
            "SELECT hash_chain FROM audit_log ORDER BY id DESC LIMIT 1"
        ) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else "0" * 64
    
    def _calculate_hash(self, data: str) -> str:
        """Calculate SHA-256 hash."""
        import hashlib
        return hashlib.sha256(data.encode()).hexdigest()
    
    async def query_events(
        self,
        event_type: Optional[str] = None,
        user_id: Optional[str] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """
        Query audit events.
        
        Args:
            event_type: Filter by event type
            user_id: Filter by user
            start_time: Filter by start time
            end_time: Filter by end time
            limit: Maximum results
            offset: Pagination offset
            
        Returns:
            List of audit events
        """
        conditions = []
        params = []
        
        if event_type:
            conditions.append("event_type = ?")
            params.append(event_type)
        
        if user_id:
            conditions.append("user_id = ?")
            params.append(user_id)
        
        if start_time:
            conditions.append("timestamp >= ?")
            params.append(start_time.isoformat())
        
        if end_time:
            conditions.append("timestamp <= ?")
            params.append(end_time.isoformat())
        
        where_clause = " AND ".join(conditions) if conditions else "1=1"
        
        sql = f"""
            SELECT * FROM audit_log
            WHERE {where_clause}
            ORDER BY timestamp DESC
            LIMIT ? OFFSET ?
        """
        params.extend([limit, offset])
        
        async with self._db.execute(sql, params) as cursor:
            rows = await cursor.fetchall()
            return [self._row_to_dict(row) for row in rows]
    
    async def cleanup_old_events(self) -> int:
        """
        Remove events older than retention period.
        
        Returns:
            Number of events deleted
        """
        cutoff = datetime.utcnow() - timedelta(days=self._retention_days)
        
        await self._db.execute(
            "DELETE FROM audit_log WHERE timestamp < ?",
            (cutoff.isoformat(),)
        )
        await self._db.commit()
        
        # Get number of deleted rows
        async with self._db.execute("SELECT changes()") as cursor:
            deleted = (await cursor.fetchone())[0]
        
        if deleted > 0:
            self.logger.info(f"[Audit] Cleaned up {deleted} old events")
        
        return deleted
    
    async def verify_integrity(self) -> bool:
        """
        Verify the integrity of the audit log chain.
        
        Returns:
            True if integrity verified
        """
        async with self._db.execute(
            "SELECT id, event_type, event_data, hash_chain FROM audit_log ORDER BY id"
        ) as cursor:
            rows = await cursor.fetchall()
        
        prev_hash = "0" * 64
        
        for row in rows:
            event_id, event_type, event_data, stored_hash = row
            data_string = f"{event_type}:{event_data}:{prev_hash}"
            calculated_hash = self._calculate_hash(data_string)
            
            if calculated_hash != stored_hash:
                self.logger.error(
                    f"[Audit] Integrity check failed at event {event_id}"
                )
                return False
            
            prev_hash = stored_hash
        
        self.logger.info("[Audit] Integrity verified")
        return True
    
    async def get_stats(self) -> Dict[str, Any]:
        """Get audit log statistics."""
        async with self._db.execute("SELECT COUNT(*) FROM audit_log") as cursor:
            total = (await cursor.fetchone())[0]
        
        async with self._db.execute(
            "SELECT COUNT(DISTINCT event_type) FROM audit_log"
        ) as cursor:
            event_types = (await cursor.fetchone())[0]
        
        async with self._db.execute(
            "SELECT MIN(timestamp), MAX(timestamp) FROM audit_log"
        ) as cursor:
            row = await cursor.fetchone()
            oldest = row[0] if row else None
            newest = row[1] if row else None
        
        return {
            "total_events": total,
            "event_types": event_types,
            "oldest_event": oldest,
            "newest_event": newest,
            "retention_days": self._retention_days,
        }
    
    async def export_to_json(self, filepath: str):
        """Export audit log to JSON file."""
        events = await self.query_events(limit=10000)
        
        with open(filepath, "w") as f:
            json.dump(events, f, indent=2, default=str)
        
        self.logger.info(f"[Audit] Exported {len(events)} events to {filepath}")
    
    async def shutdown(self):
        """Shutdown audit logger."""
        if self._db:
            await self._db.close()
            self._initialized = False
            self.logger.info("[Audit] Shutdown")
    
    def _row_to_dict(self, row) -> Dict[str, Any]:
        """Convert database row to dictionary."""
        return {
            "id": row[0],
            "timestamp": row[1],
            "event_type": row[2],
            "event_data": json.loads(row[3]) if row[3] else None,
            "user_id": row[4],
            "source_ip": row[5],
            "correlation_id": row[6],
            "hash_chain": row[7],
        }
