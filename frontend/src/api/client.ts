import type {
  AudioTranscribeResponse,
  ChatMessage,
  ChatSession,
  ChatTurnResponse,
  HealthResponse,
  ReportOutlineProposal,
  SourceDocument,
  SourceListResponse,
  SseEventPacket,
} from "../types/workspace";

const API_URL_STORAGE_KEY = "workspace_api_base_url";

export function normalizeBaseUrl(rawUrl: string): string {
  return rawUrl.trim().replace(/\/+$/, "");
}

export function getApiBaseUrl(): string {
  if (typeof window !== "undefined") {
    const saved = window.localStorage.getItem(API_URL_STORAGE_KEY);
    if (saved && saved.trim()) {
      return normalizeBaseUrl(saved);
    }
  }
  const envUrl = import.meta.env.VITE_API_BASE_URL as string | undefined;
  return envUrl ? normalizeBaseUrl(envUrl) : "";
}

export function setApiBaseUrl(url: string): string {
  const normalized = normalizeBaseUrl(url);
  if (typeof window !== "undefined") {
    if (normalized) {
      window.localStorage.setItem(API_URL_STORAGE_KEY, normalized);
    } else {
      window.localStorage.removeItem(API_URL_STORAGE_KEY);
    }
  }
  return normalized;
}

function buildUrl(path: string): string {
  const base = getApiBaseUrl();
  if (!base) {
    return path;
  }
  if (path.startsWith("http://") || path.startsWith("https://")) {
    return path;
  }
  return `${base}${path.startsWith("/") ? "" : "/"}${path}`;
}

function baseHeaders(extra?: HeadersInit): Headers {
  const headers = new Headers(extra);
  headers.set("ngrok-skip-browser-warning", "true");
  return headers;
}

async function parseErrorMessage(resp: Response): Promise<string> {
  try {
    const body = (await resp.json()) as { message?: string; detail?: string };
    return body.message || body.detail || `HTTP ${resp.status}`;
  } catch {
    return `HTTP ${resp.status} ${resp.statusText}`.trim();
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(buildUrl(path), {
    ...init,
    headers: baseHeaders(init?.headers),
  });
  if (!resp.ok) {
    throw new Error(await parseErrorMessage(resp));
  }
  return (await resp.json()) as T;
}

export async function fetchHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/api/v1/health");
}

export async function fetchSources(): Promise<SourceListResponse> {
  return requestJson<SourceListResponse>("/api/v1/sources");
}

export async function uploadSourceFile(file: File): Promise<SourceDocument> {
  const form = new FormData();
  form.append("file", file, file.name);
  return requestJson<SourceDocument>("/api/v1/sources/upload", {
    method: "POST",
    body: form,
  });
}

export async function deleteSource(docId: string): Promise<void> {
  await requestJson(`/api/v1/sources/${encodeURIComponent(docId)}`, {
    method: "DELETE",
  });
}

export async function transcribeVoiceClip(
  blob: Blob,
  filename = "voice.webm",
  language = "vi"
): Promise<AudioTranscribeResponse> {
  const form = new FormData();
  form.append("file", blob, filename);
  form.append("language", language);
  return requestJson<AudioTranscribeResponse>("/api/v1/audio/transcribe", {
    method: "POST",
    body: form,
  });
}

export async function fetchSessions(): Promise<ChatSession[]> {
  return requestJson<ChatSession[]>("/api/v1/sessions");
}

export async function createSession(
  title = "Phiên nghiên cứu mới"
): Promise<ChatSession> {
  return requestJson<ChatSession>("/api/v1/sessions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title }),
  });
}

export async function fetchSessionMessages(
  sessionId: string
): Promise<ChatMessage[]> {
  const data = await requestJson<{ session_id: string; messages: ChatMessage[] }>(
    `/api/v1/sessions/${encodeURIComponent(sessionId)}/messages`
  );
  return data.messages;
}

export async function deleteSession(sessionId: string): Promise<void> {
  await requestJson(`/api/v1/sessions/${encodeURIComponent(sessionId)}`, {
    method: "DELETE",
  });
}

export async function resumeHitlTurn(params: {
  sessionId: string;
  approved: boolean;
  outline?: ReportOutlineProposal;
  feedback?: string;
}): Promise<ChatTurnResponse> {
  return requestJson<ChatTurnResponse>("/api/v1/chat/resume", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      session_id: params.sessionId,
      approved: params.approved,
      outline: params.outline ?? null,
      feedback: params.feedback ?? "",
    }),
  });
}

export async function downloadExportReport(
  downloadUrl: string,
  filename: string
): Promise<void> {
  const resp = await fetch(buildUrl(downloadUrl), {
    method: "GET",
    headers: baseHeaders(),
  });
  if (!resp.ok) {
    throw new Error(await parseErrorMessage(resp));
  }
  const blob = await resp.blob();
  const objectUrl = URL.createObjectURL(blob);
  try {
    const anchor = document.createElement("a");
    anchor.href = objectUrl;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
  } finally {
    URL.revokeObjectURL(objectUrl);
  }
}

export function parseSseLines(chunkBuffer: string): {
  events: SseEventPacket[];
  remainder: string;
} {
  const normalized = chunkBuffer.replace(/\r\n/g, "\n");
  const blocks = normalized.split("\n\n");
  const remainder = blocks.pop() ?? "";
  const events: SseEventPacket[] = [];

  for (const block of blocks) {
    if (!block.trim()) {
      continue;
    }
    let eventName = "message";
    const dataLines: string[] = [];
    for (const line of block.split("\n")) {
      if (line.startsWith("event:")) {
        eventName = line.slice("event:".length).trim();
      } else if (line.startsWith("data:")) {
        dataLines.push(line.slice("data:".length).trim());
      }
    }
    if (dataLines.length > 0) {
      const rawJson = dataLines.join("\n");
      try {
        events.push({ event: eventName, data: JSON.parse(rawJson) });
      } catch {
        events.push({ event: eventName, data: rawJson });
      }
    }
  }
  return { events, remainder };
}

export interface StreamHandlers {
  onSession?: (sessionId: string) => void;
  onStep?: (step: { node: string; step: string }) => void;
  onToken?: (delta: string) => void;
  onComplete?: (payload: ChatTurnResponse) => void;
  onInterrupted?: (payload: ChatTurnResponse) => void;
  onError?: (message: string) => void;
}

export async function streamChatTurn(
  message: string,
  sessionId: string | null,
  handlers: StreamHandlers,
  signal?: AbortSignal
): Promise<void> {
  const resp = await fetch(buildUrl("/api/v1/chat/stream"), {
    method: "POST",
    headers: baseHeaders({
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    }),
    body: JSON.stringify({
      message,
      session_id: sessionId,
    }),
    signal,
  });

  if (!resp.ok) {
    throw new Error(await parseErrorMessage(resp));
  }
  if (!resp.body) {
    throw new Error("Trình duyệt không hỗ trợ đọc SSE stream từ server.");
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  const dispatchPacket = (pkt: SseEventPacket) => {
    switch (pkt.event) {
      case "session": {
        const d = pkt.data as { session_id?: string };
        if (d.session_id) handlers.onSession?.(d.session_id);
        break;
      }
      case "step":
        handlers.onStep?.(pkt.data as { node: string; step: string });
        break;
      case "token": {
        const d = pkt.data as { delta?: string };
        if (d.delta) handlers.onToken?.(d.delta);
        break;
      }
      case "complete":
        handlers.onComplete?.(pkt.data as ChatTurnResponse);
        break;
      case "interrupted":
        handlers.onInterrupted?.(pkt.data as ChatTurnResponse);
        break;
      case "error": {
        const d = pkt.data as { message?: string };
        handlers.onError?.(d.message || "Lỗi xử lý Agent stream.");
        break;
      }
      default:
        break;
    }
  };

  while (true) {
    const { done, value } = await reader.read();
    if (done) {
      buffer += decoder.decode();
      if (buffer.trim()) {
        const parsed = parseSseLines(`${buffer}\n\n`);
        for (const pkt of parsed.events) {
          dispatchPacket(pkt);
        }
      }
      break;
    }
    buffer += decoder.decode(value, { stream: true });
    const parsed = parseSseLines(buffer);
    buffer = parsed.remainder;
    for (const pkt of parsed.events) {
      dispatchPacket(pkt);
    }
  }
}
