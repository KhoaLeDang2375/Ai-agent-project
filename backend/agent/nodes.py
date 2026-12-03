import json
from typing import Any, Dict, List

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langgraph.types import interrupt

from backend.agent.state import (
    FlashcardArtifact,
    GeneratedReportContent,
    IntentDecision,
    QuizArtifact,
    RelevanceGrade,
    ReportOutlineProposal,
    WorkspaceAgentState,
)
from backend.agent.tools import WorkspaceToolset
from backend.infrastructure.external.llm_provider import AgentLLMBackend
from backend.infrastructure.parsers.report_exporter import ReportExporter, ReportSection


class WorkspaceAgentNodes:
    """Node implementations for the LangGraph Autonomous Study & Research Agent."""

    def __init__(
        self,
        llm: AgentLLMBackend,
        toolset: WorkspaceToolset,
        report_exporter: ReportExporter,
    ) -> None:
        self.llm = llm
        self.toolset = toolset
        self.report_exporter = report_exporter

    @staticmethod
    def _format_recent_history(messages: List[BaseMessage], limit: int = 6) -> str:
        recent = messages[-limit:] if messages else []
        lines: List[str] = []
        for msg in recent:
            role = "User" if isinstance(msg, HumanMessage) else "Assistant"
            lines.append(f"{role}: {str(msg.content)[:400]}")
        return "\n".join(lines)

    @staticmethod
    def _format_internal_contexts(contexts: List[Dict[str, Any]]) -> str:
        if not contexts:
            return "(Không có trích đoạn phù hợp trong kho tài liệu nội bộ)"
        blocks: List[str] = []
        for idx, ctx in enumerate(contexts, start=1):
            label = ctx.get("citation_label") or f"[{ctx.get('filename', 'source')}]"
            blocks.append(f"[{idx}] {label}\n{ctx.get('text', '')}")
        return "\n\n".join(blocks)

    @staticmethod
    def _format_web_results(web_results: List[Dict[str, Any]]) -> str:
        if not web_results:
            return ""
        blocks: List[str] = []
        for idx, item in enumerate(web_results, start=1):
            blocks.append(
                f"[Web {idx}] {item.get('title', '')} ({item.get('url', '')})\n{item.get('snippet', '')}"
            )
        return "\n\n".join(blocks)

    def router_node(self, state: WorkspaceAgentState) -> Dict[str, Any]:
        """Classify user intent, resolve referenced files, and reset per-turn outputs."""
        user_query = (state.get("user_query") or "").strip()
        if not user_query and state.get("messages"):
            user_query = str(state["messages"][-1].content).strip()

        ready_docs = self.toolset.list_ready_documents()
        docs_summary = (
            ", ".join(f"{d.filename} ({d.source_type.value})" for d in ready_docs)
            or "Chưa có tài liệu nào được nạp."
        )
        history_text = self._format_recent_history(state.get("messages", [])[:-1])

        system_prompt = (
            "Bạn là bộ điều phối (Supervisor Router) cho Trợ lý Nghiên cứu & Học tập Đa phương thức.\n"
            "Hãy phân tích câu hỏi mới nhất dựa trên lịch sử chat và danh sách tài liệu hiện có để chọn đúng intent:\n"
            "- 'general_chat': chào hỏi, trò chuyện xã giao không cần tra tài liệu.\n"
            "- 'knowledge_qa': hỏi đáp, giải thích, tóm tắt dựa trên tài liệu PDF/DOCX/Audio đã nạp (hoặc tra cứu kiến thức).\n"
            "- 'cross_compare': so sánh, đối chiếu nội dung giữa nhiều tài liệu hoặc giữa file Audio và PDF/DOCX.\n"
            "- 'study_kit': yêu cầu tạo bộ câu hỏi trắc nghiệm ('quiz') hoặc thẻ ghi nhớ ('flashcards').\n"
            "- 'report_generation': yêu cầu viết báo cáo chi tiết, tổng hợp bài thu hoạch hoặc xuất file Word/Markdown.\n"
            "Chuyển câu hỏi phụ thuộc ngữ cảnh thành standalone_query đầy đủ ý."
        )
        user_prompt = (
            f"Danh sách tài liệu sẵn sàng: {docs_summary}\n\n"
            f"Lịch sử hội thoại gần đây:\n{history_text or '(Mở đầu hội thoại)'}\n\n"
            f"Câu hỏi hiện tại: {user_query}"
        )

        decision = self.llm.generate_structured(
            IntentDecision,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            tier="fast",
        )
        target_ids = self.toolset.resolve_document_ids(decision.target_filenames)

        return {
            "user_query": user_query,
            "intent": decision.intent,
            "artifact_type": decision.artifact_type,
            "item_count": decision.item_count,
            "export_format": decision.export_format,
            "active_query": decision.standalone_query.strip() or user_query,
            "target_document_ids": target_ids,
            "needs_web_search": decision.needs_web_search,
            "rewrite_count": 0,
            "retrieved_contexts": [],
            "web_results": [],
            "study_artifact": None,
            "report_outline": None,
            "outline_approved": False,
            "outline_feedback": "",
            "exported_report": None,
            "agent_steps": [f"Phân loại yêu cầu: {decision.intent}"],
            "final_answer": "",
        }

    def general_chat_node(self, state: WorkspaceAgentState) -> Dict[str, Any]:
        """Handle conversational prompts directly with chat history."""
        system = SystemMessage(
            content=(
                "Bạn là Trợ lý Nghiên cứu AI thân thiện, trả lời ngắn gọn, tự nhiên bằng tiếng Việt."
            )
        )
        history = list(state.get("messages", []))[-8:]
        reply = self.llm.generate_chat([system, *history], tier="primary")
        steps = [*state.get("agent_steps", []), "Trả lời hội thoại trực tiếp"]
        return {
            "messages": [AIMessage(content=reply)],
            "final_answer": reply,
            "agent_steps": steps,
        }

    def retrieve_node(self, state: WorkspaceAgentState) -> Dict[str, Any]:
        """Search local Vector DB (and Web if explicitly requested)."""
        query = state.get("active_query") or state.get("user_query") or ""
        target_ids = state.get("target_document_ids") or None
        contexts = self.toolset.search_knowledge_base(query=query, document_ids=target_ids)

        steps = [*state.get("agent_steps", []), f"Tra cứu kho tri thức ({len(contexts)} đoạn)"]
        web_results = list(state.get("web_results", []))
        if state.get("needs_web_search") and not web_results:
            web_results = self.toolset.web_search_supplement(query=query)
            steps.append(f"Tra cứu Web bổ sung ({len(web_results)} kết quả)")

        return {
            "retrieved_contexts": contexts,
            "web_results": web_results,
            "agent_steps": steps,
        }

    def cross_compare_node(self, state: WorkspaceAgentState) -> Dict[str, Any]:
        """Retrieve balanced contexts from multiple documents/audio for comparison."""
        query = state.get("active_query") or state.get("user_query") or ""
        target_ids = state.get("target_document_ids") or None
        contexts = self.toolset.cross_compare_sources(query=query, document_ids=target_ids)

        steps = [
            *state.get("agent_steps", []),
            f"Đối chiếu đa nguồn ({len(contexts)} đoạn trích dẫn)",
        ]
        web_results = list(state.get("web_results", []))
        if state.get("needs_web_search") and not web_results:
            web_results = self.toolset.web_search_supplement(query=query)
            steps.append(f"Tra cứu Web bổ sung ({len(web_results)} kết quả)")

        return {
            "retrieved_contexts": contexts,
            "web_results": web_results,
            "agent_steps": steps,
        }

    def grade_and_rewrite_node(self, state: WorkspaceAgentState) -> Dict[str, Any]:
        """Evaluate retrieval relevance; rewrite query once or trigger web fallback if needed."""
        query = state.get("active_query") or state.get("user_query") or ""
        contexts = state.get("retrieved_contexts", [])
        rewrite_count = int(state.get("rewrite_count", 0))
        steps = list(state.get("agent_steps", []))
        web_results = list(state.get("web_results", []))

        if not contexts and not self.toolset.list_ready_documents():
            if not web_results:
                web_results = self.toolset.web_search_supplement(query=query)
                steps.append(f"Kho tài liệu trống, tra Web bổ sung ({len(web_results)} kết quả)")
            return {
                "web_results": web_results,
                "agent_steps": steps,
            }

        preview = "\n".join(
            f"- {c.get('citation_label', '')}: {str(c.get('text', ''))[:320]}"
            for c in contexts[:4]
        ) or "(Không tìm thấy đoạn văn nào vượt ngưỡng tương đồng)"

        grade = self.llm.generate_structured(
            RelevanceGrade,
            system_prompt=(
                "Bạn là bộ chấm điểm chất lượng truy xuất (Relevance Grader). "
                "Đánh giá xem các đoạn trích dẫn có đủ thông tin liên quan để trả lời câu hỏi không. "
                "Nếu không đủ và cần thử từ khóa tìm kiếm khác, đặt is_relevant=false và đề xuất rewritten_query. "
                "Nếu tài liệu nội bộ không chứa câu trả lời và cần tra Internet, đặt needs_web_fallback=true."
            ),
            user_prompt=f"Câu hỏi: {query}\n\nTrích đoạn tìm được:\n{preview}",
            tier="fast",
        )

        if not grade.is_relevant and rewrite_count < 1 and grade.rewritten_query.strip():
            rewritten = grade.rewritten_query.strip()
            steps.append(f"Viết lại truy vấn: '{rewritten}'")
            return {
                "active_query": rewritten,
                "rewrite_count": rewrite_count + 1,
                "agent_steps": steps,
            }

        if not grade.is_relevant and grade.needs_web_fallback and not web_results:
            web_results = self.toolset.web_search_supplement(query=query)
            steps.append(f"Bổ sung kiến thức từ Web ({len(web_results)} kết quả)")
        else:
            steps.append("Đánh giá ngữ cảnh đạt yêu cầu")

        return {
            "web_results": web_results,
            "agent_steps": steps,
        }

    def synthesize_answer_node(self, state: WorkspaceAgentState) -> Dict[str, Any]:
        """Generate grounded Vietnamese answer distinguishing internal citations and web sources."""
        user_query = state.get("user_query") or ""
        contexts = state.get("retrieved_contexts", [])
        web_results = state.get("web_results", [])

        internal_block = self._format_internal_contexts(contexts)
        web_block = self._format_web_results(web_results)

        system = SystemMessage(
            content=(
                "Bạn là Trợ lý Nghiên cứu Đa phương thức thông minh.\n"
                "QUY TẮC TRÍCH DẪN NGHIÊM NGẶT:\n"
                "1. Khi dùng thông tin từ tài liệu đã nạp, BẮT BUỘC giữ nguyên nhãn trích dẫn dạng [tên_file - Trang X] hoặc [tên_file - MM:SS–MM:SS].\n"
                "2. Phân biệt rạch ròi giữa [Nguồn tài liệu của bạn] và [Nguồn Web mở rộng] (nếu có).\n"
                "3. Nếu cả tài liệu nội bộ lẫn Web đều không có thông tin, hãy nói rõ phần nào chưa có dữ liệu, không bịa đặt."
            )
        )
        history = list(state.get("messages", []))[:-1][-4:]
        context_prompt = (
            f"=== [Nguồn tài liệu của bạn] ===\n{internal_block}\n\n"
            + (f"=== [Nguồn Web mở rộng] ===\n{web_block}\n\n" if web_block else "")
            + f"=== CÂU HỎI HIỆN TẠI ===\n{user_query}"
        )

        answer = self.llm.generate_chat(
            [system, *history, HumanMessage(content=context_prompt)],
            tier="primary",
        )
        steps = [*state.get("agent_steps", []), "Tổng hợp câu trả lời kèm trích dẫn"]
        return {
            "messages": [AIMessage(content=answer)],
            "final_answer": answer,
            "agent_steps": steps,
        }

    def retrieve_for_artifact_node(self, state: WorkspaceAgentState) -> Dict[str, Any]:
        """Gather broad contexts across target or ready documents for Quiz/Flashcards/Report."""
        query = state.get("active_query") or state.get("user_query") or ""
        target_ids = state.get("target_document_ids") or None
        ready_docs = self.toolset.list_ready_documents()

        if (target_ids and len(target_ids) >= 2) or (not target_ids and len(ready_docs) >= 2):
            contexts = self.toolset.cross_compare_sources(
                query=query, document_ids=target_ids, per_doc_parents=3
            )
        else:
            contexts = self.toolset.search_knowledge_base(
                query=query, document_ids=target_ids, top_parents=6
            )

        steps = [
            *state.get("agent_steps", []),
            f"Thu thập ngữ liệu tổng hợp ({len(contexts)} đoạn)",
        ]
        return {
            "retrieved_contexts": contexts,
            "agent_steps": steps,
        }

    def study_kit_node(self, state: WorkspaceAgentState) -> Dict[str, Any]:
        """Generate structured Quiz or Flashcards artifact for interactive UI rendering."""
        artifact_type = state.get("artifact_type") or "quiz"
        item_count = int(state.get("item_count") or 5)
        user_query = state.get("user_query") or ""
        contexts = state.get("retrieved_contexts", [])
        internal_block = self._format_internal_contexts(contexts)

        if artifact_type == "flashcards":
            artifact = self.llm.generate_structured(
                FlashcardArtifact,
                system_prompt=(
                    f"Tạo đúng {item_count} thẻ Flashcard học tập bằng tiếng Việt dựa trên tài liệu dưới đây. "
                    "Mỗi thẻ cần ghi rõ source_citation theo đúng nhãn [tên_file - Trang X] hoặc [tên_file - MM:SS–MM:SS]."
                ),
                user_prompt=f"Yêu cầu: {user_query}\n\nNgữ liệu:\n{internal_block}",
                tier="primary",
            )
            summary = f"Đã tạo bộ **{len(artifact.cards)} Flashcards**: *{artifact.title}*."
        else:
            artifact = self.llm.generate_structured(
                QuizArtifact,
                system_prompt=(
                    f"Tạo đúng {item_count} câu hỏi trắc nghiệm 4 lựa chọn (options gồm 4 đáp án, correct_index từ 0 đến 3) "
                    "bằng tiếng Việt dựa trên tài liệu dưới đây. Giải thích ngắn gọn và ghi source_citation."
                ),
                user_prompt=f"Yêu cầu: {user_query}\n\nNgữ liệu:\n{internal_block}",
                tier="primary",
            )
            summary = f"Đã tạo bộ **{len(artifact.questions)} câu trắc nghiệm**: *{artifact.title}*."

        steps = [*state.get("agent_steps", []), f"Sinh học liệu tương tác ({artifact_type})"]
        return {
            "study_artifact": artifact.model_dump(),
            "messages": [AIMessage(content=summary)],
            "final_answer": summary,
            "agent_steps": steps,
        }

    def plan_outline_node(self, state: WorkspaceAgentState) -> Dict[str, Any]:
        """Generate a structured report outline before pausing for Human-in-the-Loop approval."""
        user_query = state.get("user_query") or ""
        export_fmt = state.get("export_format") or "docx"
        contexts = state.get("retrieved_contexts", [])
        internal_block = self._format_internal_contexts(contexts)

        proposal = self.llm.generate_structured(
            ReportOutlineProposal,
            system_prompt=(
                "Lập dàn ý chi tiết bằng tiếng Việt cho báo cáo nghiên cứu dựa trên yêu cầu và ngữ liệu bên dưới. "
                "Đặt export_format phù hợp ('docx' hoặc 'md')."
            ),
            user_prompt=(
                f"Yêu cầu: {user_query}\nĐịnh dạng ưu tiên: {export_fmt}\n\nNgữ liệu:\n{internal_block}"
            ),
            tier="primary",
        )
        outline_dict = proposal.model_dump()
        steps = [*state.get("agent_steps", []), "Đề xuất dàn ý chờ người dùng duyệt"]
        return {
            "report_outline": outline_dict,
            "agent_steps": steps,
        }

    def human_review_outline_node(self, state: WorkspaceAgentState) -> Dict[str, Any]:
        """Pause LangGraph execution via interrupt() so the user can approve or edit the outline."""
        proposed_outline = state.get("report_outline") or {}
        decision = interrupt(
            {
                "type": "outline_approval",
                "outline": proposed_outline,
                "message": "Vui lòng duyệt hoặc chỉnh sửa dàn ý trước khi hệ thống viết báo cáo và xuất file.",
            }
        )

        if not isinstance(decision, dict):
            decision = {"approved": bool(decision)}

        steps = list(state.get("agent_steps", []))
        if decision.get("approved", True) is False:
            cancel_msg = "Đã hủy tổng hợp báo cáo theo yêu cầu của bạn."
            steps.append("Người dùng từ chối dàn ý báo cáo")
            return {
                "outline_approved": False,
                "final_answer": cancel_msg,
                "messages": [AIMessage(content=cancel_msg)],
                "agent_steps": steps,
            }

        final_outline = decision.get("outline") or proposed_outline
        feedback = str(decision.get("feedback") or "").strip()
        steps.append("Người dùng đã duyệt dàn ý báo cáo")
        return {
            "report_outline": final_outline,
            "outline_approved": True,
            "outline_feedback": feedback,
            "agent_steps": steps,
        }

    def write_report_node(self, state: WorkspaceAgentState) -> Dict[str, Any]:
        """Write full report sections from the approved outline and export DOCX/MD to disk."""
        outline = state.get("report_outline") or {}
        feedback = state.get("outline_feedback") or ""
        contexts = state.get("retrieved_contexts", [])
        internal_block = self._format_internal_contexts(contexts)

        outline_json = json.dumps(outline, ensure_ascii=False, indent=2)
        report_content = self.llm.generate_structured(
            GeneratedReportContent,
            system_prompt=(
                "Bạn là chuyên gia tổng hợp báo cáo nghiên cứu. "
                "Hãy viết đầy đủ nội dung từng mục bám sát dàn ý đã được duyệt và ngữ liệu nguồn. "
                "Giữ trích dẫn [tên_file - Trang X] hoặc [tên_file - MM:SS–MM:SS] trong nội dung."
            ),
            user_prompt=(
                f"Dàn ý đã duyệt:\n{outline_json}\n\n"
                + (f"Góp ý bổ sung của người dùng: {feedback}\n\n" if feedback else "")
                + f"Ngữ liệu nguồn:\n{internal_block}"
            ),
            tier="primary",
        )

        citations: List[str] = []
        seen_cites = set()
        for ctx in contexts:
            lbl = ctx.get("citation_label")
            if lbl and lbl not in seen_cites:
                seen_cites.add(lbl)
                citations.append(lbl)

        fmt = outline.get("export_format") or state.get("export_format") or "docx"
        if fmt not in ("docx", "md"):
            fmt = "docx"

        sections = [
            ReportSection(heading=s.heading, content=s.content)
            for s in report_content.sections
        ]
        exported = self.report_exporter.export(
            title=report_content.title,
            executive_summary=report_content.executive_summary,
            sections=sections,
            fmt=fmt,
            citations=citations,
        )

        summary = (
            f"Đã hoàn tất báo cáo **{report_content.title}** và xuất file `{exported.filename}` "
            f"({len(sections)} phần)."
        )
        steps = [*state.get("agent_steps", []), f"Xuất báo cáo {exported.format.upper()}"]
        return {
            "exported_report": exported.model_dump(),
            "messages": [AIMessage(content=summary)],
            "final_answer": summary,
            "agent_steps": steps,
        }
