import asyncio
import threading
from pathlib import Path
from typing import Any, AsyncIterator, Dict, List, Optional

from backend.agent.graph import WorkspaceAgentRunner
from backend.core.exceptions import DocumentNotFoundError, UnsupportedMediaTypeError
from backend.core.models import ChatMessage, ChatSession, SourceType
from backend.infrastructure.db.sqlite_repo import SQLiteMetadataRepository
from backend.infrastructure.parsers.whisper_stt import (
    SpeechToTextProvider,
    TranscriptResult,
)
from backend.infrastructure.vector.chroma_repo import ChromaVectorRepository
from backend.services.ingestion_service import IngestionService


class WorkspaceService:
    """Async application service orchestrating sessions, chat streaming, HITL resume, voice STT, and exports."""

    def __init__(
        self,
        sqlite_repo: SQLiteMetadataRepository,
        chroma_repo: ChromaVectorRepository,
        ingestion_service: IngestionService,
        agent_runner: WorkspaceAgentRunner,
        transcriber: SpeechToTextProvider,
        exports_dir: Path,
    ) -> None:
        self.sqlite_repo = sqlite_repo
        self.chroma_repo = chroma_repo
        self.ingestion_service = ingestion_service
        self.agent_runner = agent_runner
        self.transcriber = transcriber
        self.exports_dir = Path(exports_dir)
        self.exports_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _derive_session_title(first_message: str) -> str:
        clean = " ".join((first_message or "").split()).strip()
        if not clean:
            return "Cuộc trò chuyện mới"
        return clean[:57] + "..." if len(clean) > 60 else clean

    def _ensure_session_sync(
        self, session_id: Optional[str], first_message: str
    ) -> ChatSession:
        if session_id:
            existing = self.sqlite_repo.get_session(session_id)
            if existing is not None:
                return existing
            return self.sqlite_repo.create_session(
                title=self._derive_session_title(first_message),
                session_id=session_id,
            )
        return self.sqlite_repo.create_session(
            title=self._derive_session_title(first_message)
        )

    @staticmethod
    def _attach_download_url(payload: Dict[str, Any]) -> Dict[str, Any]:
        enriched = dict(payload)
        exported = enriched.get("exported_report")
        if isinstance(exported, dict) and exported.get("filename"):
            exported_copy = dict(exported)
            exported_copy["download_url"] = f"/api/v1/exports/{exported_copy['filename']}"
            enriched["exported_report"] = exported_copy
        return enriched

    @staticmethod
    def _build_assistant_metadata(payload: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "status": payload.get("status", "completed"),
            "intent": payload.get("intent"),
            "citations": payload.get("citations", []),
            "web_results": payload.get("web_results", []),
            "study_artifact": payload.get("study_artifact"),
            "exported_report": payload.get("exported_report"),
            "interrupt": payload.get("interrupt"),
            "agent_steps": payload.get("agent_steps", []),
        }

    def _persist_assistant_result_sync(
        self, session_id: str, payload: Dict[str, Any]
    ) -> ChatMessage:
        if payload.get("status") == "interrupted":
            interrupt_data = payload.get("interrupt") or {}
            content = str(
                interrupt_data.get("message")
                or "Đề xuất dàn ý báo cáo đang chờ bạn duyệt."
            )
        else:
            content = str(payload.get("answer") or "")
        return self.sqlite_repo.add_message(
            session_id=session_id,
            role="assistant",
            content=content,
            metadata=self._build_assistant_metadata(payload),
        )

    async def alist_sessions(self) -> List[ChatSession]:
        return await asyncio.to_thread(self.sqlite_repo.list_sessions)

    async def acreate_session(
        self, title: str = "Cuộc trò chuyện mới", session_id: Optional[str] = None
    ) -> ChatSession:
        return await asyncio.to_thread(
            self.sqlite_repo.create_session, title, session_id
        )

    async def aget_session_messages(self, session_id: str) -> List[ChatMessage]:
        session = await asyncio.to_thread(self.sqlite_repo.get_session, session_id)
        if session is None:
            raise DocumentNotFoundError(f"Không tìm thấy phiên trò chuyện: {session_id}")
        return await asyncio.to_thread(self.sqlite_repo.get_messages, session_id)

    async def adelete_session(self, session_id: str) -> bool:
        return await asyncio.to_thread(self.sqlite_repo.delete_session, session_id)

    async def achat_turn(
        self, message: str, session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Run one synchronous-style turn asynchronously and persist messages."""
        def _prepare_user() -> ChatSession:
            sess = self._ensure_session_sync(session_id, message)
            self.sqlite_repo.add_message(sess.id, "user", message)
            return sess

        session = await asyncio.to_thread(_prepare_user)
        raw_result = await self.agent_runner.ainvoke_turn(session.id, message)
        enriched = self._attach_download_url(raw_result)
        await asyncio.to_thread(self._persist_assistant_result_sync, session.id, enriched)
        return enriched

    async def astream_chat_turn(
        self, message: str, session_id: Optional[str] = None
    ) -> AsyncIterator[Dict[str, Any]]:
        """Stream SSE events (session, step, token, complete/interrupted) without blocking the event loop."""
        def _prepare_user() -> ChatSession:
            sess = self._ensure_session_sync(session_id, message)
            self.sqlite_repo.add_message(sess.id, "user", message)
            return sess

        session = await asyncio.to_thread(_prepare_user)
        yield {"event": "session", "data": {"session_id": session.id}}

        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[Optional[Dict[str, Any]]] = asyncio.Queue()
        sentinel = object()

        def _producer() -> None:
            try:
                for evt in self.agent_runner.stream_turn_events(session.id, message):
                    loop.call_soon_threadsafe(queue.put_nowait, evt)
            except Exception as exc:
                loop.call_soon_threadsafe(
                    queue.put_nowait,
                    {"event": "error", "data": {"message": str(exc)}},
                )
            finally:
                loop.call_soon_threadsafe(queue.put_nowait, sentinel)  # type: ignore[arg-type]

        worker = threading.Thread(target=_producer, daemon=True)
        worker.start()

        while True:
            item = await queue.get()
            if item is sentinel:
                break
            assert item is not None
            evt_name = item.get("event")
            if evt_name in ("complete", "interrupted"):
                enriched = self._attach_download_url(item["data"])
                await asyncio.to_thread(
                    self._persist_assistant_result_sync, session.id, enriched
                )
                yield {"event": evt_name, "data": enriched}
            else:
                yield item

    async def aresume_turn(
        self,
        session_id: str,
        approved: bool = True,
        outline: Optional[Dict[str, Any]] = None,
        feedback: str = "",
    ) -> Dict[str, Any]:
        """Resume an interrupted Human-in-the-Loop turn and persist the resulting response."""
        session = await asyncio.to_thread(self.sqlite_repo.get_session, session_id)
        if session is None:
            raise DocumentNotFoundError(f"Không tìm thấy phiên trò chuyện: {session_id}")

        decision = {
            "approved": approved,
            "outline": outline,
            "feedback": feedback,
        }
        raw_result = await self.agent_runner.aresume_turn(session_id, decision)
        enriched = self._attach_download_url(raw_result)
        await asyncio.to_thread(self._persist_assistant_result_sync, session_id, enriched)
        return enriched

    async def atranscribe_voice(
        self,
        file_path: Path,
        original_filename: str,
        language: Optional[str] = "vi",
    ) -> TranscriptResult:
        """Validate audio extension and transcribe short voice input asynchronously."""
        if IngestionService.detect_source_type(original_filename) != SourceType.AUDIO:
            raise UnsupportedMediaTypeError(
                f"File '{original_filename}' không phải định dạng âm thanh được hỗ trợ."
            )
        return await asyncio.to_thread(
            self.transcriber.transcribe_file, file_path, language
        )

    def resolve_export_file(self, filename: str) -> Path:
        """Safely resolve an exported report filename inside exports_dir, preventing traversal."""
        if not filename or ".." in filename or Path(filename).name != filename:
            raise DocumentNotFoundError(f"Không tìm thấy file báo cáo: {filename}")
        base_dir = self.exports_dir.resolve()
        target = (base_dir / filename).resolve()
        if not target.is_relative_to(base_dir) or not target.is_file():
            raise DocumentNotFoundError(f"Không tìm thấy file báo cáo: {filename}")
        return target
