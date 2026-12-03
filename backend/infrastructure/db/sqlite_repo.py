import json
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

from backend.core.exceptions import StorageError
from backend.core.models import (
    ChatMessage,
    ChatSession,
    SourceDocument,
    SourceStatus,
    SourceType,
    utc_now_iso,
)


class SQLiteMetadataRepository:
    """SQLite repository for source document metadata, chat sessions, and messages."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA foreign_keys=ON;")
            yield conn
            conn.commit()
        except sqlite3.Error as exc:
            conn.rollback()
            raise StorageError(f"SQLite operation failed: {exc}") from exc
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    source_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    page_count INTEGER,
                    duration_sec REAL,
                    chunk_count INTEGER NOT NULL DEFAULT 0,
                    error_message TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_messages_session_created
                ON messages(session_id, created_at);
                """
            )

    @staticmethod
    def _row_to_document(row: sqlite3.Row) -> SourceDocument:
        return SourceDocument(
            id=row["id"],
            filename=row["filename"],
            source_type=SourceType(row["source_type"]),
            status=SourceStatus(row["status"]),
            file_path=row["file_path"],
            page_count=row["page_count"],
            duration_sec=row["duration_sec"],
            chunk_count=row["chunk_count"],
            error_message=row["error_message"],
            created_at=row["created_at"],
        )

    def upsert_document(self, doc: SourceDocument) -> SourceDocument:
        """Insert or update a source document record."""
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO documents (
                    id, filename, source_type, status, file_path,
                    page_count, duration_sec, chunk_count, error_message, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    filename = excluded.filename,
                    source_type = excluded.source_type,
                    status = excluded.status,
                    file_path = excluded.file_path,
                    page_count = excluded.page_count,
                    duration_sec = excluded.duration_sec,
                    chunk_count = excluded.chunk_count,
                    error_message = excluded.error_message
                """,
                (
                    doc.id,
                    doc.filename,
                    doc.source_type.value,
                    doc.status.value,
                    doc.file_path,
                    doc.page_count,
                    doc.duration_sec,
                    doc.chunk_count,
                    doc.error_message,
                    doc.created_at,
                ),
            )
        return doc

    def get_document(self, doc_id: str) -> Optional[SourceDocument]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM documents WHERE id = ?", (doc_id,)
            ).fetchone()
        return self._row_to_document(row) if row is not None else None

    def list_documents(self) -> List[SourceDocument]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM documents ORDER BY created_at DESC"
            ).fetchall()
        return [self._row_to_document(r) for r in rows]

    def delete_document(self, doc_id: str) -> bool:
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
            return cursor.rowcount > 0

    def create_session(
        self, title: str = "New Chat", session_id: Optional[str] = None
    ) -> ChatSession:
        now = utc_now_iso()
        session = ChatSession(
            id=session_id or str(uuid.uuid4()),
            title=title,
            created_at=now,
            updated_at=now,
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO sessions (id, title, created_at, updated_at)
                VALUES (?, ?, ?, ?)
                """,
                (session.id, session.title, session.created_at, session.updated_at),
            )
        return session

    def get_session(self, session_id: str) -> Optional[ChatSession]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE id = ?", (session_id,)
            ).fetchone()
        if row is None:
            return None
        return ChatSession(
            id=row["id"],
            title=row["title"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def list_sessions(self) -> List[ChatSession]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM sessions ORDER BY updated_at DESC"
            ).fetchall()
        return [
            ChatSession(
                id=r["id"],
                title=r["title"],
                created_at=r["created_at"],
                updated_at=r["updated_at"],
            )
            for r in rows
        ]

    def delete_session(self, session_id: str) -> bool:
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            return cursor.rowcount > 0

    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ChatMessage:
        msg = ChatMessage(
            id=str(uuid.uuid4()),
            session_id=session_id,
            role=role,
            content=content,
            metadata=metadata or {},
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO messages (id, session_id, role, content, metadata_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    msg.id,
                    msg.session_id,
                    msg.role,
                    msg.content,
                    json.dumps(msg.metadata, ensure_ascii=False),
                    msg.created_at,
                ),
            )
            conn.execute(
                "UPDATE sessions SET updated_at = ? WHERE id = ?",
                (msg.created_at, session_id),
            )
        return msg

    def get_messages(self, session_id: str) -> List[ChatMessage]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM messages WHERE session_id = ? ORDER BY created_at ASC",
                (session_id,),
            ).fetchall()
        return [
            ChatMessage(
                id=r["id"],
                session_id=r["session_id"],
                role=r["role"],
                content=r["content"],
                metadata=json.loads(r["metadata_json"] or "{}"),
                created_at=r["created_at"],
            )
            for r in rows
        ]
