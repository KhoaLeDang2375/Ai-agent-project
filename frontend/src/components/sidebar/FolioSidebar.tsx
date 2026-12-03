import React, { useRef, useState } from "react";
import {
  FileAudio,
  FileText,
  MessageSquarePlus,
  RefreshCw,
  Settings2,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { getApiBaseUrl, setApiBaseUrl } from "../../api/client";
import type { ChatSession, HealthResponse, SourceDocument } from "../../types/workspace";

interface FolioSidebarProps {
  isOpen: boolean;
  onCloseMobile: () => void;
  health: HealthResponse | null;
  healthError: string | null;
  onRefreshConnection: () => Promise<void>;
  sources: SourceDocument[];
  totalChunks: number;
  uploading: boolean;
  uploadError: string | null;
  onUploadFile: (file: File) => Promise<void>;
  onDeleteSource: (docId: string) => Promise<void>;
  sessions: ChatSession[];
  activeSessionId: string | null;
  onNewSession: () => void;
  onSelectSession: (sessionId: string) => void;
  onDeleteSession: (sessionId: string) => Promise<void>;
}

function formatDuration(sec?: number | null): string {
  if (sec == null || Number.isNaN(sec)) return "";
  const total = Math.max(0, Math.round(sec));
  const mins = Math.floor(total / 60);
  const rem = total % 60;
  return `${String(mins).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
}

export const FolioSidebar: React.FC<FolioSidebarProps> = ({
  isOpen,
  onCloseMobile,
  health,
  healthError,
  onRefreshConnection,
  sources,
  totalChunks,
  uploading,
  uploadError,
  onUploadFile,
  onDeleteSource,
  sessions,
  activeSessionId,
  onNewSession,
  onSelectSession,
  onDeleteSession,
}) => {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [dragging, setDragging] = useState(false);
  const [showTunnelConfig, setShowTunnelConfig] = useState(false);
  const [tunnelUrlInput, setTunnelUrlInput] = useState(() => getApiBaseUrl());

  const handleFiles = async (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) return;
    for (const file of Array.from(fileList)) {
      await onUploadFile(file);
    }
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  const handleSaveTunnel = async (e: React.FormEvent) => {
    e.preventDefault();
    setApiBaseUrl(tunnelUrlInput);
    await onRefreshConnection();
    setShowTunnelConfig(false);
  };

  const activeBaseUrl = getApiBaseUrl();

  return (
    <aside
      className={`folio-rail ${isOpen ? "open" : ""}`}
      aria-label="Kho tài liệu và phiên nghiên cứu"
    >
      <div className="rail-header">
        <div className="brand-row">
          <div>
            <h1 className="brand-title">Research Studio</h1>
            <p className="brand-subtitle">Multimodal LangGraph</p>
          </div>
          <button
            type="button"
            className="conn-pill"
            onClick={() => setShowTunnelConfig((prev) => !prev)}
            title="Cấu hình URL Backend (Local hoặc Kaggle Tunnel)"
          >
            <span className={`conn-dot ${health ? "" : "offline"}`} />
            <span>{activeBaseUrl ? "Tunnel" : "Local"}</span>
            <Settings2 size={12} />
          </button>
        </div>

        {showTunnelConfig && (
          <form className="tunnel-panel" onSubmit={handleSaveTunnel}>
            <label htmlFor="tunnel-url-input">
              Backend URL (để trống = proxy local, hoặc dán link Cloudflared/Ngrok)
            </label>
            <input
              id="tunnel-url-input"
              type="url"
              className="tunnel-input"
              placeholder="https://xxx.trycloudflare.com"
              value={tunnelUrlInput}
              onChange={(e) => setTunnelUrlInput(e.target.value)}
            />
            <div className="tunnel-actions">
              <button type="submit" className="btn-primary" style={{ padding: "5px 10px", fontSize: "0.75rem" }}>
                Kết nối
              </button>
              <button
                type="button"
                className="btn-secondary"
                style={{ padding: "5px 10px", fontSize: "0.75rem" }}
                onClick={async () => {
                  setTunnelUrlInput("");
                  setApiBaseUrl("");
                  await onRefreshConnection();
                  setShowTunnelConfig(false);
                }}
              >
                Mặc định
              </button>
            </div>
          </form>
        )}

        {healthError && (
          <div className="rail-alert" role="alert">
            Mất kết nối API: {healthError}
          </div>
        )}
      </div>

      <div className="rail-scroll">
        {/* Upload Dropzone */}
        <section>
          <div className="rail-section-title">
            <span>Nạp nguồn tri thức</span>
            <button
              type="button"
              className="icon-btn-rail"
              onClick={() => void onRefreshConnection()}
              aria-label="Làm mới trạng thái"
              title="Làm mới"
            >
              <RefreshCw size={13} />
            </button>
          </div>

          <div
            role="button"
            tabIndex={0}
            className={`dropzone ${dragging ? "dragging" : ""}`}
            onClick={() => fileInputRef.current?.click()}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                fileInputRef.current?.click();
              }
            }}
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragging(false);
              void handleFiles(e.dataTransfer.files);
            }}
          >
            <UploadCloud size={20} color="#C84B31" />
            <span className="dropzone-main">
              {uploading ? "Đang xử lý OCR / Whisper / Index..." : "Kéo thả hoặc chọn tệp"}
            </span>
            <span className="dropzone-sub">PDF · DOCX · MP3 · WAV · M4A</span>
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.docx,.mp3,.wav,.m4a,.webm,.ogg,.flac"
              multiple
              hidden
              onChange={(e) => void handleFiles(e.target.files)}
            />
          </div>

          {uploadError && (
            <div className="rail-alert" style={{ marginTop: 8 }} role="alert">
              {uploadError}
            </div>
          )}
        </section>

        {/* Sources Ledger */}
        <section>
          <div className="rail-section-title">
            <span>Tài liệu ({sources.length})</span>
            <span>{totalChunks} vectors</span>
          </div>

          {sources.length === 0 ? (
            <p style={{ fontSize: "0.78rem", color: "#9da299", margin: 0 }}>
              Chưa có tài liệu nào. Hãy tải lên PDF, Word hoặc file ghi âm.
            </p>
          ) : (
            <div className="rail-list">
              {sources.map((doc) => (
                <div key={doc.id} className="source-item">
                  <div className="source-meta-wrap">
                    <div className="source-name" title={doc.filename}>
                      {doc.source_type === "audio" ? (
                        <FileAudio size={13} style={{ marginRight: 5, verticalAlign: "-2px" }} />
                      ) : (
                        <FileText size={13} style={{ marginRight: 5, verticalAlign: "-2px" }} />
                      )}
                      {doc.filename}
                    </div>
                    <div className="source-badges">
                      <span className={`type-badge ${doc.source_type}`}>
                        {doc.source_type}
                      </span>
                      {doc.page_count != null && <span>{doc.page_count} tr.</span>}
                      {doc.duration_sec != null && (
                        <span>{formatDuration(doc.duration_sec)}</span>
                      )}
                      <span>{doc.chunk_count} chunks</span>
                      {doc.status === "failed" && (
                        <span style={{ color: "#ff9c8a" }}>Lỗi</span>
                      )}
                    </div>
                  </div>
                  <button
                    type="button"
                    className="icon-btn-rail"
                    aria-label={`Xóa ${doc.filename}`}
                    title={`Xóa ${doc.filename}`}
                    onClick={() => void onDeleteSource(doc.id)}
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Research Sessions */}
        <section>
          <div className="rail-section-title">
            <span>Phiên nghiên cứu ({sessions.length})</span>
          </div>

          <button
            type="button"
            className="new-session-btn"
            onClick={() => {
              onNewSession();
              onCloseMobile();
            }}
          >
            <MessageSquarePlus size={15} />
            <span>Phiên nghiên cứu mới</span>
          </button>

          <div className="rail-list">
            {sessions.map((sess) => (
              <div
                key={sess.id}
                className={`session-item ${sess.id === activeSessionId ? "active" : ""}`}
              >
                <button
                  type="button"
                  style={{
                    flex: 1,
                    minWidth: 0,
                    background: "none",
                    border: "none",
                    color: "inherit",
                    textAlign: "left",
                    padding: 0,
                    cursor: "pointer",
                  }}
                  onClick={() => {
                    onSelectSession(sess.id);
                    onCloseMobile();
                  }}
                >
                  <div className="session-title" title={sess.title}>
                    {sess.title}
                  </div>
                </button>
                <button
                  type="button"
                  className="icon-btn-rail"
                  aria-label={`Xóa phiên ${sess.title}`}
                  onClick={() => void onDeleteSession(sess.id)}
                >
                  <Trash2 size={13} />
                </button>
              </div>
            ))}
          </div>
        </section>
      </div>
    </aside>
  );
};
