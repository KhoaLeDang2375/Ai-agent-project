# Graph Report - AI-agent-project  (2026-12-03)

## Corpus Check
- 57 files · ~21,002 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 645 nodes · 1746 edges · 35 communities (18 shown, 17 thin omitted)
- Extraction: 89% EXTRACTED · 11% INFERRED · 0% AMBIGUOUS · INFERRED: 190 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- FastAPI Routes & App
- Workspace Async Service
- FastAPI DI & Exceptions
- Document Parsing & Chunking
- FastAPI Routes & App
- React Workspace Shell & Sidebar
- Interactive Study & HITL Cards
- Module Group 7
- LangGraph Nodes & Schemas
- LangGraph Nodes & Schemas
- Whisper Speech-to-Text
- Groq LLM Provider
- FastAPI Routes & App
- Module Group 13
- StateGraph Routing & Compilation
- FastAPI DI & Exceptions
- Module Group 16
- Ingestion Service & EasyOCR
- Frontend Typed API & SSE Client
- FastAPI DI & Exceptions
- React Workspace Shell & Sidebar
- Module Group 21
- LangGraph Nodes & Schemas
- FastAPI Routes & App
- React Workspace Shell & Sidebar
- Workspace Async Service
- FastAPI Routes & App
- Interactive Study & HITL Cards
- Module Group 29
- FastAPI Routes & App

## God Nodes (most connected - your core abstractions)
1. `SQLiteMetadataRepository` - 41 edges
2. `IngestionService` - 37 edges
3. `WorkspaceAgentRunner` - 34 edges
4. `ChromaVectorRepository` - 34 edges
5. `WorkspaceService` - 34 edges
6. `WorkspaceAgentNodes` - 33 edges
7. `Settings` - 31 edges
8. `WorkspaceContainer` - 27 edges
9. `WorkspaceToolset` - 25 edges
10. `WorkspaceAgentState` - 23 edges

## Surprising Connections (you probably didn't know these)
- `build_workspace_graph()` --uses--> `WorkspaceAgentNodes`  [INFERRED]
  backend/agent/graph.py → backend/agent/nodes.py
- `WorkspaceAgentRunner` --uses--> `WorkspaceAgentNodes`  [INFERRED]
  backend/agent/graph.py → backend/agent/nodes.py
- `WorkspaceAgentRunner` --uses--> `WorkspaceToolset`  [INFERRED]
  backend/agent/graph.py → backend/agent/tools.py
- `WorkspaceAgentRunner` --uses--> `Settings`  [INFERRED]
  backend/agent/graph.py → backend/core/config.py
- `WorkspaceAgentRunner` --uses--> `SQLiteMetadataRepository`  [INFERRED]
  backend/agent/graph.py → backend/infrastructure/db/sqlite_repo.py

## Import Cycles
- None detected.

## Communities (35 total, 17 thin omitted)

### Community 0 - "FastAPI Routes & App"
Cohesion: 0.07
Nodes (11): get_health(), get_source(), list_sources(), SourceListResponse, resolve_device(), ChildChunkRecord, PageOrSegment, SourceStatus (+3 more)

### Community 1 - "Workspace Async Service"
Cohesion: 0.07
Nodes (8): ChatMessage, ChatSession, SourceDocument, utc_now_iso(), SQLiteMetadataRepository, WorkspaceService, _prepare_user(), _prepare_user()

### Community 2 - "FastAPI DI & Exceptions"
Cohesion: 0.07
Nodes (7): WorkspaceAgentRunner, get_app_settings(), get_container(), get_ingestion_service(), get_workspace_service(), WorkspaceContainer, EasyOCREngine

### Community 3 - "Document Parsing & Chunking"
Cohesion: 0.09
Nodes (6): HybridDocumentParser, ParsedDocumentResult, OCREngine, ExportedReport, ReportExporter, ReportSection

### Community 4 - "FastAPI Routes & App"
Cohesion: 0.11
Nodes (16): chat_stream(), chat_turn(), create_session(), delete_session(), get_session_messages(), list_sessions(), resume_turn(), AudioTranscribeResponse (+8 more)

### Community 5 - "React Workspace Shell & Sidebar"
Cohesion: 0.13
Nodes (29): baseHeaders(), buildUrl(), createSession(), deleteSession(), deleteSource(), downloadExportReport(), fetchHealth(), fetchSessionMessages() (+21 more)

### Community 6 - "Interactive Study & HITL Cards"
Cohesion: 0.15
Nodes (14): ExportReadyCard(), FlashcardDeck(), FlashcardDeckProps, OutlineApprovalCardProps, OPTION_LETTERS, QuizCard(), QuizCardProps, INTENT_LABELS (+6 more)

### Community 7 - "Module Group 7"
Cohesion: 0.16
Nodes (9): FlashcardArtifact, FlashcardItem, GeneratedReportContent, IntentDecision, OutlineSectionPlan, QuizArtifact, QuizQuestion, RelevanceGrade (+1 more)

### Community 9 - "LangGraph Nodes & Schemas"
Cohesion: 0.13
Nodes (3): WorkspaceToolset, format_mm_ss(), RetrievedContext

### Community 10 - "Whisper Speech-to-Text"
Cohesion: 0.15
Nodes (5): TranscriptionError, DualModeWhisperTranscriber, merge_utterances_into_segments(), RawTranscriptUtterance, TranscriptResult

### Community 12 - "FastAPI Routes & App"
Cohesion: 0.16
Nodes (4): get_settings(), Settings, create_app(), lifespan()

### Community 14 - "StateGraph Routing & Compilation"
Cohesion: 0.22
Nodes (6): build_workspace_graph(), _route_after_artifact_retrieve(), _route_after_grade(), _route_after_human_review(), _route_after_router(), WorkspaceAgentState

### Community 15 - "FastAPI DI & Exceptions"
Cohesion: 0.24
Nodes (4): ConfigurationError, DocumentNotFoundError, DocumentParsingError, WorkspaceError

### Community 16 - "Module Group 16"
Cohesion: 0.18
Nodes (3): DuckDuckGoSearchProvider, WebSearchProvider, WebSearchResult

### Community 18 - "Frontend Typed API & SSE Client"
Cohesion: 0.15
Nodes (13): ExportReadyCardProps, AudioTranscribeResponse, ChatMessage, ExportedReportInfo, FlashcardItem, InterruptPayload, OutlineSectionPlan, QuizQuestion (+5 more)

### Community 19 - "FastAPI DI & Exceptions"
Cohesion: 0.23
Nodes (11): _error_response(), register_exception_handlers(), handle_config_error(), handle_embedding_error(), handle_llm_error(), handle_not_found(), handle_parsing_error(), handle_storage_error() (+3 more)

### Community 20 - "React Workspace Shell & Sidebar"
Cohesion: 0.24
Nodes (9): CitationInspector(), CitationInspectorProps, MessageItemProps, VoiceRecorderButton(), startRecording(), VoiceRecorderButtonProps, STARTER_PROMPTS, RetrievedCitation (+1 more)

### Community 24 - "React Workspace Shell & Sidebar"
Cohesion: 0.33
Nodes (8): setApiBaseUrl(), FolioSidebar(), handleSaveTunnel(), FolioSidebarProps, formatDuration(), ChatSession, HealthResponse, SourceDocument

## Knowledge Gaps
- **17 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `WorkspaceAgentRunner` connect `FastAPI DI & Exceptions` to `FastAPI Routes & App`, `Workspace Async Service`, `Document Parsing & Chunking`, `Module Group 7`, `LangGraph Nodes & Schemas`, `LangGraph Nodes & Schemas`, `Groq LLM Provider`, `FastAPI Routes & App`, `Module Group 13`, `StateGraph Routing & Compilation`, `Module Group 16`, `Ingestion Service & EasyOCR`, `Module Group 21`, `LangGraph Nodes & Schemas`, `Workspace Async Service`?**
  _High betweenness centrality (0.080) - this node is a cross-community bridge._
- **Are the 11 inferred relationships involving `SQLiteMetadataRepository` (e.g. with `WorkspaceAgentRunner` and `WorkspaceToolset`) actually correct?**
  _`SQLiteMetadataRepository` has 11 INFERRED edges - model-reasoned connections that need verification._
- **Should `FastAPI Routes & App` be split into smaller, more focused modules?**
  _Cohesion score 0.07263157894736842 - nodes in this community are weakly interconnected._
- **Why does `WorkspaceService` connect `Workspace Async Service` to `FastAPI Routes & App`, `FastAPI DI & Exceptions`, `Whisper Speech-to-Text`, `FastAPI Routes & App`, `Module Group 13`, `FastAPI DI & Exceptions`, `Ingestion Service & EasyOCR`, `FastAPI Routes & App`, `Workspace Async Service`?**
  _High betweenness centrality (0.057) - this node is a cross-community bridge._
- **Are the 20 inferred relationships involving `IngestionService` (e.g. with `get_ingestion_service()` and `WorkspaceContainer`) actually correct?**
  _`IngestionService` has 20 INFERRED edges - model-reasoned connections that need verification._
- **Should `Workspace Async Service` be split into smaller, more focused modules?**
  _Cohesion score 0.06936026936026936 - nodes in this community are weakly interconnected._
- **Why does `WorkspaceAgentNodes` connect `LangGraph Nodes & Schemas` to `FastAPI DI & Exceptions`, `Document Parsing & Chunking`, `Module Group 7`, `LangGraph Nodes & Schemas`, `StateGraph Routing & Compilation`, `LangGraph Nodes & Schemas`?**
  _High betweenness centrality (0.057) - this node is a cross-community bridge._