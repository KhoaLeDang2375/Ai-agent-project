import React, { useState } from "react";
import { Download, FileText } from "lucide-react";
import { downloadExportReport } from "../../api/client";
import type { ExportedReportInfo } from "../../types/workspace";

interface ExportReadyCardProps {
  report: ExportedReportInfo;
}

export const ExportReadyCard: React.FC<ExportReadyCardProps> = ({ report }) => {
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const sizeKb = Math.max(1, Math.round(report.size_bytes / 1024));
  const downloadPath =
    report.download_url || `/api/v1/exports/${encodeURIComponent(report.filename)}`;

  const handleDownload = async () => {
    setDownloading(true);
    setError(null);
    try {
      await downloadExportReport(downloadPath, report.filename);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không thể tải tệp báo cáo.");
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div className="export-card">
      <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
        <FileText size={20} color="var(--signal-ok)" />
        <div>
          <div style={{ fontWeight: 600, fontSize: "0.9rem" }}>
            {report.filename}
          </div>
          <div
            style={{
              fontFamily: "var(--font-mono)",
              fontSize: "0.73rem",
              color: "var(--ink-secondary)",
            }}
          >
            Định dạng {report.format.toUpperCase()} · {sizeKb} KB
          </div>
        </div>
      </div>

      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
        <button
          type="button"
          className="btn-primary"
          disabled={downloading}
          onClick={() => void handleDownload()}
        >
          <Download size={15} />
          <span>{downloading ? "Đang tải..." : "Tải báo cáo về máy"}</span>
        </button>
      </div>

      {error && (
        <div style={{ width: "100%", fontSize: "0.8rem", color: "var(--signal-err)" }}>
          {error}
        </div>
      )}
    </div>
  );
};
