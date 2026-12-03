import asyncio
import re
import sqlite3
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from backend.agent.nodes import WorkspaceAgentNodes
from backend.agent.state import WorkspaceAgentState
from backend.agent.tools import WorkspaceToolset
from backend.core.config import Settings, get_settings
from backend.infrastructure.db.sqlite_repo import SQLiteMetadataRepository
from backend.infrastructure.external.llm_provider import (
    AgentLLMBackend,
    GroqLLMProvider,
)
from backend.infrastructure.external.web_search import (
    DuckDuckGoSearchProvider,
    WebSearchProvider,
)
from backend.infrastructure.parsers.report_exporter import ReportExporter
from backend.infrastructure.vector.chroma_repo import ChromaVectorRepository
from backend.infrastructure.vector.embedding_provider import (
    EmbeddingProvider,
    SentenceTransformerEmbeddingProvider,
)
from backend.infrastructure.vector.reranker_provider import CrossEncoderRerankerProvider


def _route_after_router(state: WorkspaceAgentState) -> str:
    intent = state.get("intent", "knowledge_qa")
    if intent == "general_chat":
        return "general_chat"
    if intent == "cross_compare":
        return "cross_compare"
    if intent in ("study_kit", "report_generation"):
        return "retrieve_for_artifact"
    return "retrieve"


def _route_after_grade(state: WorkspaceAgentState) -> str:
    # Loop back to retrieve once if grade_and_rewrite incremented rewrite_count and no web fallback was chosen
    steps = state.get("agent_steps", [])
    if steps and steps[-1].startswith("Viết lại truy vấn:"):
        return "retrieve"
    return "synthesize_answer"


def _route_after_artifact_retrieve(state: WorkspaceAgentState) -> str:
    if state.get("intent") == "report_generation":
        return "plan_outline"
    return "study_kit"


def _route_after_human_review(state: WorkspaceAgentState) -> str:
    if state.get("outline_approved"):
        return "write_report"
    return END


def build_workspace_graph(
    nodes: WorkspaceAgentNodes,
    checkpointer: SqliteSaver,
):
    """Assemble and compile the LangGraph StateGraph for the Study & Research Agent."""
    builder = StateGraph(WorkspaceAgentState)

    builder.add_node("router", nodes.router_node)
    builder.add_node("general_chat", nodes.general_chat_node)
    builder.add_node("retrieve", nodes.retrieve_node)
    builder.add_node("cross_compare", nodes.cross_compare_node)
    builder.add_node("grade_and_rewrite", nodes.grade_and_rewrite_node)
    builder.add_node("synthesize_answer", nodes.synthesize_answer_node)
    builder.add_node("retrieve_for_artifact", nodes.retrieve_for_artifact_node)
    builder.add_node("study_kit", nodes.study_kit_node)
    builder.add_node("plan_outline", nodes.plan_outline_node)
    builder.add_node("human_review_outline", nodes.human_review_outline_node)
    builder.add_node("write_report", nodes.write_report_node)

    builder.add_edge(START, "router")
    builder.add_conditional_edges(
        "router",
        _route_after_router,
        {
            "general_chat": "general_chat",
            "retrieve": "retrieve",
            "cross_compare": "cross_compare",
            "retrieve_for_artifact": "retrieve_for_artifact",
        },
    )

    builder.add_edge("general_chat", END)
    builder.add_edge("retrieve", "grade_and_rewrite")
    builder.add_conditional_edges(
        "grade_and_rewrite",
        _route_after_grade,
        {
            "retrieve": "retrieve",
            "synthesize_answer": "synthesize_answer",
        },
    )
    builder.add_edge("cross_compare", "synthesize_answer")
    builder.add_edge("synthesize_answer", END)

    builder.add_conditional_edges(
        "retrieve_for_artifact",
        _route_after_artifact_retrieve,
        {
            "study_kit": "study_kit",
            "plan_outline": "plan_outline",
        },
    )
    builder.add_edge("study_kit", END)

    builder.add_edge("plan_outline", "human_review_outline")
    builder.add_conditional_edges(
        "human_review_outline",
        _route_after_human_review,
        {
            "write_report": "write_report",
            END: END,
        },
    )
    builder.add_edge("write_report", END)

    return builder.compile(checkpointer=checkpointer)


class WorkspaceAgentRunner:
    """High-level runner managing LangGraph execution, HITL interrupts, and persistence."""

    def __init__(
        self,
        llm: AgentLLMBackend,
        sqlite_repo: SQLiteMetadataRepository,
        chroma_repo: ChromaVectorRepository,
        embedding_provider: EmbeddingProvider,
        reranker_provider: Optional[CrossEncoderRerankerProvider],
        web_search_provider: Optional[WebSearchProvider],
        report_exporter: ReportExporter,
        checkpoint_db_path: Path,
        settings: Optional[Settings] = None,
    ) -> None:
        self.chroma_repo = chroma_repo
        self.checkpoint_db_path = Path(checkpoint_db_path)
        self.checkpoint_db_path.parent.mkdir(parents=True, exist_ok=True)
        self._checkpoint_conn = sqlite3.connect(
            str(self.checkpoint_db_path),
            check_same_thread=False,
        )
        self.checkpointer = SqliteSaver(self._checkpoint_conn)
        self.checkpointer.setup()

        toolset = WorkspaceToolset(
            sqlite_repo=sqlite_repo,
            chroma_repo=chroma_repo,
            embedding_provider=embedding_provider,
            reranker_provider=reranker_provider,
            web_search_provider=web_search_provider,
            settings=settings,
        )
        nodes = WorkspaceAgentNodes(
            llm=llm,
            toolset=toolset,
            report_exporter=report_exporter,
        )
        self.graph = build_workspace_graph(nodes=nodes, checkpointer=self.checkpointer)

    @classmethod
    def from_settings(cls, settings: Optional[Settings] = None) -> "WorkspaceAgentRunner":
        """Build a wired WorkspaceAgentRunner from application settings."""
        cfg = settings or get_settings()
        cfg.ensure_directories()

        return cls(
            llm=GroqLLMProvider(settings=cfg),
            sqlite_repo=SQLiteMetadataRepository(cfg.sqlite_db_path),
            chroma_repo=ChromaVectorRepository(cfg.chroma_dir),
            embedding_provider=SentenceTransformerEmbeddingProvider(
                model_name=cfg.EMBEDDING_MODEL,
                device=cfg.EMBEDDING_DEVICE,
            ),
            reranker_provider=CrossEncoderRerankerProvider(
                model_name=cfg.RERANKER_MODEL,
                device=cfg.EMBEDDING_DEVICE,
            ),
            web_search_provider=DuckDuckGoSearchProvider(),
            report_exporter=ReportExporter(cfg.exports_dir),
            checkpoint_db_path=cfg.resolved_workspace_dir / "checkpoints.db",
            settings=cfg,
        )

    def _format_graph_result(self, session_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
        snapshot = self.graph.get_state(config)
        values = snapshot.values or {}

        if snapshot.next:
            interrupt_val = None
            for task in snapshot.tasks or ():
                interrupts = getattr(task, "interrupts", None)
                if interrupts:
                    interrupt_val = interrupts[0].value
                    break
            return {
                "status": "interrupted",
                "session_id": session_id,
                "interrupt": interrupt_val,
                "agent_steps": values.get("agent_steps", []),
            }

        return {
            "status": "completed",
            "session_id": session_id,
            "intent": values.get("intent"),
            "answer": values.get("final_answer", ""),
            "citations": values.get("retrieved_contexts", []),
            "web_results": values.get("web_results", []),
            "study_artifact": values.get("study_artifact"),
            "exported_report": values.get("exported_report"),
            "agent_steps": values.get("agent_steps", []),
        }

    def invoke_turn(self, session_id: str, user_query: str) -> Dict[str, Any]:
        """Run one user turn in a persistent session thread."""
        config = {"configurable": {"thread_id": session_id}}
        self.graph.invoke(
            {
                "messages": [HumanMessage(content=user_query)],
                "user_query": user_query,
            },
            config=config,
        )
        return self._format_graph_result(session_id, config)

    def resume_turn(self, session_id: str, decision: Dict[str, Any]) -> Dict[str, Any]:
        """Resume an interrupted session turn with the user's HITL decision."""
        config = {"configurable": {"thread_id": session_id}}
        self.graph.invoke(Command(resume=decision), config=config)
        return self._format_graph_result(session_id, config)

    @staticmethod
    def _chunk_answer_for_stream(text: str, target_chars: int = 32) -> List[str]:
        if not text:
            return []
        chunks: List[str] = []
        buf = ""
        for piece in re.findall(r"\S+\s*", text):
            if buf and len(buf) + len(piece) > target_chars:
                chunks.append(buf)
                buf = piece
            else:
                buf += piece
        if buf:
            chunks.append(buf)
        return chunks

    def stream_turn_events(
        self, session_id: str, user_query: str
    ) -> Iterator[Dict[str, Any]]:
        """Stream node progress steps, answer tokens, and terminal completion/interrupt payloads."""
        config = {"configurable": {"thread_id": session_id}}
        for update in self.graph.stream(
            {
                "messages": [HumanMessage(content=user_query)],
                "user_query": user_query,
            },
            config=config,
            stream_mode="updates",
        ):
            if not isinstance(update, dict):
                continue
            for node_name, node_payload in update.items():
                if node_name == "__interrupt__":
                    continue
                if isinstance(node_payload, dict):
                    steps = node_payload.get("agent_steps")
                    if isinstance(steps, list) and steps:
                        yield {
                            "event": "step",
                            "data": {"node": node_name, "step": str(steps[-1])},
                        }

        final_payload = self._format_graph_result(session_id, config)
        if final_payload.get("status") == "interrupted":
            yield {"event": "interrupted", "data": final_payload}
            return

        for delta in self._chunk_answer_for_stream(final_payload.get("answer", "")):
            yield {"event": "token", "data": {"delta": delta}}
        yield {"event": "complete", "data": final_payload}

    async def ainvoke_turn(self, session_id: str, user_query: str) -> Dict[str, Any]:
        """Async wrapper around invoke_turn for FastAPI endpoints."""
        return await asyncio.to_thread(self.invoke_turn, session_id, user_query)

    async def aresume_turn(
        self, session_id: str, decision: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Async wrapper around resume_turn for FastAPI endpoints."""
        return await asyncio.to_thread(self.resume_turn, session_id, decision)

    def get_session_messages(self, session_id: str):
        """Return persisted LangGraph messages for the given session thread."""
        config = {"configurable": {"thread_id": session_id}}
        snapshot = self.graph.get_state(config)
        return (snapshot.values or {}).get("messages", [])

    def close(self) -> None:
        """Close SQLite checkpointer and ChromaDB client cleanly."""
        try:
            self._checkpoint_conn.close()
        except Exception:
            pass
        self.chroma_repo.close()
