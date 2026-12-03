import React, { useState } from "react";
import { Check, FileCheck2, Plus, Trash2, X } from "lucide-react";
import type { OutlineSectionPlan, ReportOutlineProposal } from "../../types/workspace";

interface OutlineApprovalCardProps {
  initialOutline: ReportOutlineProposal;
  promptMessage: string;
  disabled?: boolean;
  onSubmitDecision: (decision: {
    approved: boolean;
    outline?: ReportOutlineProposal;
    feedback?: string;
  }) => Promise<void>;
}

export const OutlineApprovalCard: React.FC<OutlineApprovalCardProps> = ({
  initialOutline,
  promptMessage,
  disabled = false,
  onSubmitDecision,
}) => {
  const [title, setTitle] = useState(initialOutline.title);
  const [exportFormat, setExportFormat] = useState<"docx" | "md">(
    initialOutline.export_format || "docx"
  );
  const [sections, setSections] = useState<OutlineSectionPlan[]>(
    initialOutline.sections.length > 0
      ? initialOutline.sections
      : [{ heading: "1. Nội dung chính", key_points: ["Tổng hợp ý chính"] }]
  );
  const [feedback, setFeedback] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const updateSectionHeading = (idx: number, heading: string) => {
    setSections((prev) =>
      prev.map((s, i) => (i === idx ? { ...s, heading } : s))
    );
  };

  const updateSectionPoints = (idx: number, rawLines: string) => {
    const key_points = rawLines
      .split("\n")
      .map((l) => l.trim())
      .filter(Boolean);
    setSections((prev) =>
      prev.map((s, i) => (i === idx ? { ...s, key_points } : s))
    );
  };

  const addSection = () => {
    setSections((prev) => [
      ...prev,
      { heading: `${prev.length + 1}. Mục bổ sung`, key_points: ["Ý chính"] },
    ]);
  };

  const removeSection = (idx: number) => {
    setSections((prev) => prev.filter((_, i) => i !== idx));
  };

  const handleApprove = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting || disabled) return;
    setSubmitting(true);
    try {
      await onSubmitDecision({
        approved: true,
        outline: {
          title: title.trim() || initialOutline.title,
          sections,
          export_format: exportFormat,
        },
        feedback: feedback.trim(),
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleCancel = async () => {
    if (submitting || disabled) return;
    setSubmitting(true);
    try {
      await onSubmitDecision({ approved: false });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section
      className="artifact-shell"
      aria-label="Duyệt dàn ý báo cáo Human-in-the-Loop"
    >
      <div className="artifact-header">
        <div>
          <h3 className="artifact-title" style={{ display: "flex", alignItems: "center", gap: 7 }}>
            <FileCheck2 size={18} color="var(--accent)" />
            <span>Duyệt dàn ý trước khi xuất báo cáo</span>
          </h3>
          <span style={{ fontSize: "0.8rem", color: "var(--ink-secondary)" }}>
            {promptMessage}
          </span>
        </div>
        <span className="artifact-badge" style={{ background: "var(--signal-warn-soft)", color: "var(--signal-warn)" }}>
          Chờ duyệt (HITL)
        </span>
      </div>

      <form className="outline-form" onSubmit={handleApprove}>
        <div style={{ display: "grid", gridTemplateColumns: "minmax(0, 1fr) 150px", gap: 10 }}>
          <div>
            <label className="field-label" htmlFor="outline-title">
              Tiêu đề báo cáo
            </label>
            <input
              id="outline-title"
              className="studio-input"
              value={title}
              disabled={disabled || submitting}
              onChange={(e) => setTitle(e.target.value)}
            />
          </div>
          <div>
            <label className="field-label" htmlFor="outline-format">
              Định dạng xuất
            </label>
            <select
              id="outline-format"
              className="studio-select"
              value={exportFormat}
              disabled={disabled || submitting}
              onChange={(e) => setExportFormat(e.target.value as "docx" | "md")}
            >
              <option value="docx">Word (.docx)</option>
              <option value="md">Markdown (.md)</option>
            </select>
          </div>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            <span className="field-label" style={{ margin: 0 }}>
              Các mục nội dung ({sections.length})
            </span>
            <button
              type="button"
              className="btn-ghost"
              style={{ padding: "4px 9px", fontSize: "0.78rem" }}
              disabled={disabled || submitting}
              onClick={addSection}
            >
              <Plus size={14} />
              <span>Thêm mục</span>
            </button>
          </div>

          {sections.map((sec, idx) => (
            <div key={idx} className="outline-section-box">
              <div className="outline-section-head">
                <input
                  className="studio-input"
                  aria-label={`Tiêu đề mục ${idx + 1}`}
                  value={sec.heading}
                  disabled={disabled || submitting}
                  onChange={(e) => updateSectionHeading(idx, e.target.value)}
                />
                {sections.length > 1 && (
                  <button
                    type="button"
                    className="btn-ghost"
                    style={{ padding: "6px 8px" }}
                    aria-label={`Xóa mục ${idx + 1}`}
                    disabled={disabled || submitting}
                    onClick={() => removeSection(idx)}
                  >
                    <Trash2 size={14} />
                  </button>
                )}
              </div>
              <textarea
                className="studio-textarea"
                rows={2}
                aria-label={`Các ý chính của mục ${idx + 1}`}
                placeholder="Mỗi ý chính một dòng..."
                disabled={disabled || submitting}
                value={sec.key_points.join("\n")}
                onChange={(e) => updateSectionPoints(idx, e.target.value)}
              />
            </div>
          ))}
        </div>

        <div>
          <label className="field-label" htmlFor="outline-feedback">
            Ghi chú bổ sung cho Agent (tùy chọn)
          </label>
          <input
            id="outline-feedback"
            className="studio-input"
            placeholder="Ví dụ: Nhấn mạnh số liệu so sánh hoặc viết ngắn gọn dưới 2 trang..."
            disabled={disabled || submitting}
            value={feedback}
            onChange={(e) => setFeedback(e.target.value)}
          />
        </div>

        <div style={{ display: "flex", justifyContent: "flex-end", gap: 8, flexWrap: "wrap" }}>
          <button
            type="button"
            className="btn-secondary"
            disabled={disabled || submitting}
            onClick={() => void handleCancel()}
          >
            <X size={15} />
            <span>Hủy bỏ</span>
          </button>
          <button
            type="submit"
            className="btn-primary"
            disabled={disabled || submitting}
          >
            <Check size={15} />
            <span>
              {submitting
                ? "Đang tổng hợp & xuất file..."
                : `Duyệt & Xuất .${exportFormat}`}
            </span>
          </button>
        </div>
      </form>
    </section>
  );
};
