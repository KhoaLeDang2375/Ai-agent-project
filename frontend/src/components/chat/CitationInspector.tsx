import React from "react";
import { BookOpen, ExternalLink, X } from "lucide-react";
import type { RetrievedCitation, WebSearchItem } from "../../types/workspace";

interface CitationInspectorProps {
  citations: RetrievedCitation[];
  webResults: WebSearchItem[];
  selectedParentId: string | null;
  onClose: () => void;
}

export const CitationInspector: React.FC<CitationInspectorProps> = ({
  citations,
  webResults,
  selectedParentId,
  onClose,
}) => {
  return (
    <aside
      className="inspector-drawer"
      aria-label="Ngăn đối chiếu trích dẫn nguồn"
    >
      <div className="inspector-header">
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <BookOpen size={17} color="var(--accent)" />
          <h2 className="inspector-title">Trích dẫn & Dẫn chứng</h2>
        </div>
        <button
          type="button"
          className="btn-ghost"
          style={{ padding: "5px" }}
          aria-label="Đóng ngăn trích dẫn"
          onClick={onClose}
        >
          <X size={16} />
        </button>
      </div>

      <div className="inspector-scroll">
        {citations.length > 0 && (
          <div>
            <p className="field-label">Nguồn tài liệu nội bộ ({citations.length})</p>
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {citations.map((ctx, idx) => {
                const isSelected = selectedParentId === ctx.parent_id;
                return (
                  <article
                    key={`${ctx.parent_id}-${idx}`}
                    className={`evidence-card ${isSelected ? "active" : ""}`}
                  >
                    <div
                      style={{
                        fontFamily: "var(--font-mono)",
                        fontSize: "0.75rem",
                        fontWeight: 600,
                        color: "var(--accent-hover)",
                      }}
                    >
                      {ctx.citation_label || `[${ctx.filename}]`}
                    </div>
                    <div className="evidence-scores">
                      Cosine distance: {ctx.distance.toFixed(3)}
                      {ctx.rerank_score != null &&
                        ` · Rerank: ${ctx.rerank_score.toFixed(2)}`}
                    </div>
                    <p className="evidence-text">{ctx.text}</p>
                  </article>
                );
              })}
            </div>
          </div>
        )}

        {webResults.length > 0 && (
          <div>
            <p className="field-label">Nguồn Web mở rộng ({webResults.length})</p>
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {webResults.map((w, idx) => (
                <article key={idx} className="evidence-card">
                  <a
                    href={w.url}
                    target="_blank"
                    rel="noreferrer"
                    style={{
                      display: "inline-flex",
                      alignItems: "center",
                      gap: 5,
                      fontWeight: 600,
                      fontSize: "0.84rem",
                      color: "var(--accent-hover)",
                      textDecoration: "none",
                    }}
                  >
                    <span>{w.title || w.url}</span>
                    <ExternalLink size={12} />
                  </a>
                  <p className="evidence-text">{w.snippet}</p>
                </article>
              ))}
            </div>
          </div>
        )}

        {citations.length === 0 && webResults.length === 0 && (
          <p style={{ fontSize: "0.85rem", color: "var(--ink-secondary)" }}>
            Chưa có trích dẫn nào cho lượt trả lời này.
          </p>
        )}
      </div>
    </aside>
  );
};
