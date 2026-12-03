import React, { useCallback, useEffect, useRef, useState } from "react";
import { Menu, Send, Square } from "lucide-react";
import {
  deleteSession,
  deleteSource,
  fetchHealth,
  fetchSessionMessages,
  fetchSessions,
  fetchSources,
  resumeHitlTurn,
  streamChatTurn,
  uploadSourceFile,
} from "../api/client";
import type {
  ChatSession,
  HealthResponse,
  ReportOutlineProposal,
  RetrievedCitation,
  SourceDocument,
  WebSearchItem,
} from "../types/workspace";
import { CitationInspector } from "./chat/CitationInspector";
import { MessageItem, type UiMessage } from "./chat/MessageItem";
import { VoiceRecorderButton } from "./chat/VoiceRecorderButton";
import { FolioSidebar } from "./sidebar/FolioSidebar";

const STARTER_PROMPTS = [
  {
    tag: "RAG · Trích dẫn",
    label: "Tóm tắt nội dung cốt lõi trong tài liệu",
    prompt: "Hãy tóm tắt những luận điểm quan trọng nhất trong các tài liệu đã nạp kèm trích dẫn trang hoặc mốc thời gian.",
  },
  {
    tag: "Cross-Compare",
    label: "Đối chiếu giữa tài liệu PDF và file ghi âm",
    prompt: "So sánh và đối chiếu những điểm giống và khác nhau giữa tài liệu PDF/DOCX và bài giảng ghi âm.",
  },
  {
    tag: "Study Kit",
    label: "Tạo bộ 5 câu trắc nghiệm ôn tập",
    prompt: "Tạo 5 câu hỏi trắc nghiệm ôn tập kiến thức trọng tâm từ tài liệu hiện có.",
  },
  {
    tag: "HITL · Report",
    label: "Lập dàn ý & xuất báo cáo Word (.docx)",
    prompt: "Hãy tổng hợp báo cáo chi tiết từ các nguồn đã nạp và xuất file docx.",
  },
];

export const WorkspaceApp: React.FC = () => {
  const [mobileRailOpen, setMobileRailOpen] = useState(false);

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);

  const [sources, setSources] = useState<SourceDocument[]>([]);
  const [totalChunks, setTotalChunks] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<UiMessage[]>([]);
  const [resolvedInterruptIds, setResolvedInterruptIds] = useState<Set<string>>(
    () => new Set()
  );

  const [draft, setDraft] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);

  const [inspectorState, setInspectorState] = useState<{
    open: boolean;
    citations: RetrievedCitation[];
    webResults: WebSearchItem[];
    selectedParentId: string | null;
  }>({
    open: false,
    citations: [],
    webResults: [],
    selectedParentId: null,
  });

  const abortRef = useRef<AbortController | null>(null);
  const chatEndRef = useRef<HTMLDivElement | null>(null);

  const refreshWorkspace = useCallback(async () => {
    try {
      const [h, srcRes, sessList] = await Promise.all([
        fetchHealth(),
        fetchSources(),
        fetchSessions(),
      ]);
      setHealth(h);
      setHealthError(null);
      setSources(srcRes.items);
      setTotalChunks(srcRes.total_chunks);
      setSessions(sessList);
    } catch (err) {
      setHealth(null);
      setHealthError(err instanceof Error ? err.message : "Không thể kết nối Backend.");
    }
  }, []);

  useEffect(() => {
    void refreshWorkspace();
  }, [refreshWorkspace]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length, streaming]);

  const loadSession = async (sessionId: string) => {
    setActiveSessionId(sessionId);
    setChatError(null);
    try {
      const history = await fetchSessionMessages(sessionId);
      setMessages(
        history.map((m) => ({
          id: m.id,
          role: m.role,
          content: m.content,
          metadata: m.metadata || {},
        }))
      );
      setResolvedInterruptIds(new Set());
    } catch (err) {
      setChatError(
        err instanceof Error ? err.message : "Không tải được lịch sử phiên chat."
      );
    }
  };

  const handleUploadFile = async (file: File) => {
    setUploading(true);
    setUploadError(null);
    try {
      await uploadSourceFile(file);
      await refreshWorkspace();
    } catch (err) {
      setUploadError(
        err instanceof Error ? err.message : `Lỗi nạp tệp ${file.name}.`
      );
    } finally {
      setUploading(false);
    }
  };

  const handleDeleteSource = async (docId: string) => {
    setUploadError(null);
    try {
      await deleteSource(docId);
      await refreshWorkspace();
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Không xóa được tài liệu.");
    }
  };

  const handleDeleteSession = async (sessionId: string) => {
    try {
      await deleteSession(sessionId);
      if (activeSessionId === sessionId) {
        setActiveSessionId(null);
        setMessages([]);
      }
      await refreshWorkspace();
    } catch (err) {
      setChatError(err instanceof Error ? err.message : "Không xóa được phiên chat.");
    }
  };

  const sendPrompt = async (rawPrompt: string) => {
    const promptText = rawPrompt.trim();
    if (!promptText || streaming) return;

    setChatError(null);
    setDraft("");
    const userMsgId = `u-${Date.now()}`;
    const assistantMsgId = `a-${Date.now() + 1}`;

    setMessages((prev) => [
      ...prev,
      { id: userMsgId, role: "user", content: promptText, metadata: {} },
      {
        id: assistantMsgId,
        role: "assistant",
        content: "",
        metadata: { agent_steps: [] },
        streaming: true,
      },
    ]);

    const controller = new AbortController();
    abortRef.current = controller;
    setStreaming(true);

    try {
      await streamChatTurn(
        promptText,
        activeSessionId,
        {
          onSession: (sid) => {
            setActiveSessionId(sid);
          },
          onStep: ({ step }) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId
                  ? {
                      ...m,
                      metadata: {
                        ...m.metadata,
                        agent_steps: [...(m.metadata.agent_steps || []), step],
                      },
                    }
                  : m
              )
            );
          },
          onToken: (delta) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId
                  ? { ...m, content: m.content + delta }
                  : m
              )
            );
          },
          onComplete: (payload) => {
            setActiveSessionId(payload.session_id);
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId
                  ? {
                      ...m,
                      content: payload.answer,
                      streaming: false,
                      metadata: {
                        status: payload.status,
                        intent: payload.intent,
                        citations: payload.citations,
                        web_results: payload.web_results,
                        study_artifact: payload.study_artifact,
                        exported_report: payload.exported_report,
                        agent_steps: payload.agent_steps,
                      },
                    }
                  : m
              )
            );
          },
          onInterrupted: (payload) => {
            setActiveSessionId(payload.session_id);
            const promptMsg =
              payload.interrupt?.message ||
              "Vui lòng duyệt hoặc chỉnh sửa dàn ý trước khi xuất báo cáo.";
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId
                  ? {
                      ...m,
                      content: promptMsg,
                      streaming: false,
                      metadata: {
                        status: "interrupted",
                        intent: "report_generation",
                        interrupt: payload.interrupt,
                        agent_steps: payload.agent_steps,
                      },
                    }
                  : m
              )
            );
          },
          onError: (errMsg) => {
            setChatError(errMsg);
          },
        },
        controller.signal
      );
      await refreshWorkspace();
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        setChatError(
          err instanceof Error ? err.message : "Đã xảy ra lỗi khi gọi Agent."
        );
      }
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantMsgId ? { ...m, streaming: false } : m
        )
      );
    } finally {
      setStreaming(false);
      abortRef.current = null;
    }
  };

  const handleResumeOutline = async (
    messageId: string,
    decision: {
      approved: boolean;
      outline?: ReportOutlineProposal;
      feedback?: string;
    }
  ) => {
    if (!activeSessionId) return;
    setChatError(null);
    try {
      const res = await resumeHitlTurn({
        sessionId: activeSessionId,
        approved: decision.approved,
        outline: decision.outline,
        feedback: decision.feedback,
      });
      setResolvedInterruptIds((prev) => new Set(prev).add(messageId));
      setMessages((prev) => [
        ...prev,
        {
          id: `resume-${Date.now()}`,
          role: "assistant",
          content: res.answer,
          metadata: {
            status: res.status,
            intent: res.intent,
            citations: res.citations,
            web_results: res.web_results,
            exported_report: res.exported_report,
            agent_steps: res.agent_steps,
          },
        },
      ]);
      await refreshWorkspace();
    } catch (err) {
      setChatError(
        err instanceof Error ? err.message : "Không thể tiếp tục xuất báo cáo."
      );
    }
  };

  const activeSession = sessions.find((s) => s.id === activeSessionId);

  return (
    <div
      className={`studio-shell ${inspectorState.open ? "with-inspector" : ""}`}
    >
      <div
        className={`rail-backdrop ${mobileRailOpen ? "open" : ""}`}
        onClick={() => setMobileRailOpen(false)}
      />

      <FolioSidebar
        isOpen={mobileRailOpen}
        onCloseMobile={() => setMobileRailOpen(false)}
        health={health}
        healthError={healthError}
        onRefreshConnection={refreshWorkspace}
        sources={sources}
        totalChunks={totalChunks}
        uploading={uploading}
        uploadError={uploadError}
        onUploadFile={handleUploadFile}
        onDeleteSource={handleDeleteSource}
        sessions={sessions}
        activeSessionId={activeSessionId}
        onNewSession={() => {
          setActiveSessionId(null);
          setMessages([]);
          setChatError(null);
        }}
        onSelectSession={(sid) => void loadSession(sid)}
        onDeleteSession={handleDeleteSession}
      />

      <main className="main-workspace">
        <header className="workspace-topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="mobile-menu-btn"
              aria-label="Mở thanh tài liệu"
              onClick={() => setMobileRailOpen(true)}
            >
              <Menu size={18} />
            </button>
            <h2 className="workspace-heading">
              {activeSession ? activeSession.title : "Không gian Nghiên cứu Mới"}
            </h2>
          </div>

          <div className="topbar-stats">
            <span className="stat-chip">
              {health ? `${health.ready_sources} nguồn · ${health.indexed_chunks} vectors` : "Đang kiểm tra API"}
            </span>
          </div>
        </header>

        <div className="chat-scroll">
          <div className="chat-column">
            {messages.length === 0 ? (
              <section className="hero-empty">
                <p className="hero-eyebrow">Autonomous Study & Research Agent</p>
                <h2 className="hero-title">
                  Tra cứu đa phương thức, đối chiếu nguồn & tạo học liệu từ tài liệu của bạn
                </h2>
                <p className="hero-desc">
                  Tải lên PDF (kể cả trang scan tiếng Việt), Word DOCX hoặc file ghi âm bài giảng ở cột bên trái. Agent sẽ tự động trích dẫn đúng số trang / phút:giây, tạo Quiz, Flashcards hoặc lập dàn ý để bạn duyệt trước khi xuất file Word.
                </p>

                <div className="starter-grid">
                  {STARTER_PROMPTS.map((item) => (
                    <button
                      key={item.label}
                      type="button"
                      className="starter-card"
                      onClick={() => void sendPrompt(item.prompt)}
                    >
                      <span className="starter-tag">{item.tag}</span>
                      <span className="starter-label">{item.label}</span>
                      <span className="starter-hint">{item.prompt}</span>
                    </button>
                  ))}
                </div>
              </section>
            ) : (
              messages.map((msg, idx) => {
                const isLastMessage = idx === messages.length - 1;
                const outlineDisabled =
                  resolvedInterruptIds.has(msg.id) || !isLastMessage || streaming;
                return (
                  <MessageItem
                    key={msg.id}
                    message={msg}
                    outlineDisabled={outlineDisabled}
                    onInspectEvidence={(citations, webResults, focusParentId) =>
                      setInspectorState({
                        open: true,
                        citations,
                        webResults,
                        selectedParentId: focusParentId,
                      })
                    }
                    onResumeOutline={handleResumeOutline}
                  />
                );
              })
            )}

            {chatError && (
              <div
                role="alert"
                style={{
                  padding: "10px 14px",
                  borderRadius: "var(--radius-sm)",
                  background: "var(--signal-err-soft)",
                  border: "1px solid var(--signal-err)",
                  color: "var(--signal-err)",
                  fontSize: "0.86rem",
                }}
              >
                {chatError}
              </div>
            )}

            <div ref={chatEndRef} />
          </div>
        </div>

        <footer className="composer-dock">
          <form
            className="composer-box"
            onSubmit={(e) => {
              e.preventDefault();
              void sendPrompt(draft);
            }}
          >
            <textarea
              className="composer-textarea"
              aria-label="Nhập câu hỏi hoặc yêu cầu cho Agent"
              placeholder="Đặt câu hỏi tra cứu, yêu cầu tạo Quiz/Flashcards hoặc lập báo cáo..."
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  void sendPrompt(draft);
                }
              }}
            />
            <div className="composer-toolbar">
              <span className="composer-hint">
                Enter để gửi · Shift+Enter xuống dòng
              </span>
              <div className="composer-actions">
                <VoiceRecorderButton
                  disabled={streaming}
                  onTranscribed={(spoken) =>
                    setDraft((prev) => (prev ? `${prev} ${spoken}` : spoken))
                  }
                  onError={(msg) => setChatError(msg)}
                />

                {streaming ? (
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => abortRef.current?.abort()}
                  >
                    <Square size={14} fill="currentColor" />
                    <span>Dừng</span>
                  </button>
                ) : (
                  <button
                    type="submit"
                    className="btn-primary"
                    disabled={!draft.trim()}
                  >
                    <Send size={14} />
                    <span>Gửi</span>
                  </button>
                )}
              </div>
            </div>
          </form>
        </footer>
      </main>

      {inspectorState.open && (
        <CitationInspector
          citations={inspectorState.citations}
          webResults={inspectorState.webResults}
          selectedParentId={inspectorState.selectedParentId}
          onClose={() =>
            setInspectorState((prev) => ({ ...prev, open: false }))
          }
        />
      )}
    </div>
  );
};
