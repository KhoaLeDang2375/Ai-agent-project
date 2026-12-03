import React, { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { ChevronDown, ChevronRight, Globe, Quote, Sparkles } from "lucide-react";
import type {
  MessageMetadata,
  ReportOutlineProposal,
  RetrievedCitation,
  WebSearchItem,
} from "../../types/workspace";
import { ExportReadyCard } from "../artifacts/ExportReadyCard";
import { FlashcardDeck } from "../artifacts/FlashcardDeck";
import { OutlineApprovalCard } from "../artifacts/OutlineApprovalCard";
import { QuizCard } from "../artifacts/QuizCard";

export interface UiMessage {
  id: string;
  role: "user" | "assistant" | string;
  content: string;
  metadata: MessageMetadata;
  streaming?: boolean;
}

interface MessageItemProps {
  message: UiMessage;
  outlineDisabled: boolean;
  onInspectEvidence: (
    citations: RetrievedCitation[],
    webResults: WebSearchItem[],
    focusParentId: string | null
  ) => void;
  onResumeOutline: (
    messageId: string,
    decision: {
      approved: boolean;
      outline?: ReportOutlineProposal;
      feedback?: string;
    }
  ) => Promise<void>;
}

const INTENT_LABELS: Record<string, string> = {
  general_chat: "Hội thoại",
  knowledge_qa: "Tra cứu RAG",
  cross_compare: "Đối chiếu đa nguồn",
  study_kit: "Học liệu tương tác",
  report_generation: "Tổng hợp báo cáo",
};

export const MessageItem: React.FC<MessageItemProps> = ({
  message,
  outlineDisabled,
  onInspectEvidence,
  onResumeOutline,
}) => {
  const [stepsExpanded, setStepsExpanded] = useState(Boolean(message.streaming));

  if (message.role === "user") {
    return (
      <div className="msg-row user">
        <div className="msg-bubble-user">{message.content}</div>
      </div>
    );
  }

  const meta = message.metadata || {};
  const steps = meta.agent_steps || [];
  const citations = meta.citations || [];
  const webResults = meta.web_results || [];
  const artifact = meta.study_artifact;
  const interrupt = meta.interrupt;
  const exported = meta.exported_report;

  return (
    <div className="msg-row assistant">
      <article className="msg-card-assistant">
        <div className="msg-meta-bar">
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <Sparkles size={14} color="var(--accent)" />
            <span style={{ fontWeight: 600, color: "var(--ink-primary)" }}>
              Research Agent
            </span>
            {meta.intent && (
              <span className="intent-pill">
                {INTENT_LABELS[meta.intent] || meta.intent}
              </span>
            )}
          </div>

          {steps.length > 0 && (
            <button
              type="button"
              className="btn-ghost"
              style={{ padding: "2px 6px", fontSize: "0.72rem", fontFamily: "var(--font-mono)" }}
              onClick={() => setStepsExpanded((prev) => !prev)}
            >
              {stepsExpanded ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
              <span>{steps.length} bước xử lý</span>
            </button>
          )}
        </div>

        {(stepsExpanded || message.streaming) && steps.length > 0 && (
          <div className="telemetry-strip" aria-label="Nhật ký suy luận của Agent">
            {steps.map((st, i) => (
              <span key={i} className="telemetry-step">
                <span>{i > 0 ? "→" : "•"}</span>
                <span>{st}</span>
              </span>
            ))}
          </div>
        )}

        {message.content && (
          <div className="markdown-body">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {message.content}
            </ReactMarkdown>
          </div>
        )}

        {artifact && artifact.artifact_type === "quiz" && (
          <QuizCard artifact={artifact} />
        )}

        {artifact && artifact.artifact_type === "flashcards" && (
          <FlashcardDeck artifact={artifact} />
        )}

        {interrupt && interrupt.type === "outline_approval" && (
          <OutlineApprovalCard
            initialOutline={interrupt.outline}
            promptMessage={interrupt.message}
            disabled={outlineDisabled}
            onSubmitDecision={(decision) => onResumeOutline(message.id, decision)}
          />
        )}

        {exported && <ExportReadyCard report={exported} />}

        {(citations.length > 0 || webResults.length > 0) && (
          <div className="citations-bar" aria-label="Nguồn trích dẫn">
            {citations.map((ctx, idx) => (
              <button
                key={`${ctx.parent_id}-${idx}`}
                type="button"
                className="citation-chip"
                onClick={() =>
                  onInspectEvidence(citations, webResults, ctx.parent_id)
                }
              >
                <Quote size={11} />
                <span>{ctx.citation_label || `[${ctx.filename}]`}</span>
              </button>
            ))}
            {webResults.length > 0 && (
              <button
                type="button"
                className="citation-chip"
                onClick={() => onInspectEvidence(citations, webResults, null)}
              >
                <Globe size={11} />
                <span>Web ({webResults.length})</span>
              </button>
            )}
          </div>
        )}
      </article>
    </div>
  );
};
