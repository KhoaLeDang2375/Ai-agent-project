export type SourceType = "pdf" | "docx" | "audio";
export type SourceStatus = "processing" | "ready" | "failed";

export interface SourceDocument {
  id: string;
  filename: string;
  source_type: SourceType;
  status: SourceStatus;
  file_path: string;
  page_count?: number | null;
  duration_sec?: number | null;
  chunk_count: number;
  error_message?: string | null;
  created_at: string;
}

export interface SourceListResponse {
  items: SourceDocument[];
  total_chunks: number;
}

export interface HealthResponse {
  status: "ok";
  groq_configured: boolean;
  stt_provider: string;
  embedding_model: string;
  ready_sources: number;
  indexed_chunks: number;
}

export interface RetrievedCitation {
  document_id: string;
  filename: string;
  source_type: SourceType;
  parent_id: string;
  text: string;
  child_snippet: string;
  page_number?: number | null;
  start_sec?: number | null;
  end_sec?: number | null;
  distance: number;
  rerank_score?: number | null;
  citation_label?: string;
}

export interface WebSearchItem {
  title: string;
  url: string;
  snippet: string;
}

export interface QuizQuestion {
  question: string;
  options: string[];
  correct_index: number;
  explanation: string;
  source_citation?: string;
}

export interface QuizArtifact {
  artifact_type: "quiz";
  title: string;
  questions: QuizQuestion[];
}

export interface FlashcardItem {
  front: string;
  back: string;
  hint?: string | null;
  source_citation?: string;
}

export interface FlashcardArtifact {
  artifact_type: "flashcards";
  title: string;
  cards: FlashcardItem[];
}

export type StudyArtifact = QuizArtifact | FlashcardArtifact;

export interface OutlineSectionPlan {
  heading: string;
  key_points: string[];
}

export interface ReportOutlineProposal {
  title: string;
  sections: OutlineSectionPlan[];
  export_format: "docx" | "md";
}

export interface InterruptPayload {
  type: "outline_approval";
  outline: ReportOutlineProposal;
  message: string;
}

export interface ExportedReportInfo {
  filename: string;
  file_path: string;
  format: "docx" | "md";
  size_bytes: number;
  download_url?: string;
}

export interface MessageMetadata {
  status?: "completed" | "interrupted";
  intent?: string | null;
  citations?: RetrievedCitation[];
  web_results?: WebSearchItem[];
  study_artifact?: StudyArtifact | null;
  exported_report?: ExportedReportInfo | null;
  interrupt?: InterruptPayload | null;
  agent_steps?: string[];
}

export interface ChatMessage {
  id: string;
  session_id: string;
  role: "user" | "assistant" | string;
  content: string;
  metadata: MessageMetadata;
  created_at: string;
}

export interface ChatSession {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ChatTurnResponse {
  status: "completed" | "interrupted";
  session_id: string;
  intent?: string | null;
  answer: string;
  citations: RetrievedCitation[];
  web_results: WebSearchItem[];
  study_artifact?: StudyArtifact | null;
  exported_report?: ExportedReportInfo | null;
  interrupt?: InterruptPayload | null;
  agent_steps: string[];
}

export interface AudioTranscribeResponse {
  text: string;
  duration_sec: number;
  provider_used: string;
}

export interface SseEventPacket {
  event: string;
  data: unknown;
}
