# Graph Report - AI-agent-project  (2026-12-03)

## Corpus Check
- 67 files · ~24,797 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 720 nodes · 1886 edges · 28 communities (19 shown, 9 thin omitted)
- Extraction: 90% EXTRACTED · 10% INFERRED · 0% AMBIGUOUS · INFERRED: 192 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- FastAPI Routes & App
- FastAPI DI & Exceptions
- FastAPI Routes & App
- Workspace Async Service
- FastAPI Routes & App
- Document Parsing & Chunking
- Module Group 6
- FastAPI Routes & App
- React Workspace Shell & Sidebar
- Kaggle Tunnel & Demo Kit
- Whisper Speech-to-Text
- Module Group 11
- LangGraph Nodes & Schemas
- Interactive Study & HITL Cards
- Kaggle Tunnel & Demo Kit
- Frontend Typed API & SSE Client
- DOCX & Markdown Exporter
- React Workspace Shell & Sidebar
- StateGraph Routing & Compilation
- React Workspace Shell & Sidebar
- Interactive Study & HITL Cards
- Module Group 23
- Module Group 24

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
- `WorkspaceAgentRunner` --uses--> `SQLiteMetadataRepository`  [INFERRED]
  backend/agent/graph.py → backend/infrastructure/db/sqlite_repo.py
- `WorkspaceAgentRunner` --uses--> `AgentLLMBackend`  [INFERRED]
  backend/agent/graph.py → backend/infrastructure/external/llm_provider.py

## Import Cycles
- None detected.

## Communities (28 total, 9 thin omitted)

### Community 0 - "FastAPI Routes & App"
Cohesion: 0.05
Nodes (19): WorkspaceToolset, get_source(), list_sources(), get_settings(), resolve_device(), DocumentNotFoundError, StorageError, ChatMessage (+11 more)

### Community 1 - "FastAPI DI & Exceptions"
Cohesion: 0.05
Nodes (11): WorkspaceAgentRunner, get_app_settings(), get_container(), get_ingestion_service(), get_workspace_service(), WorkspaceContainer, Settings, EmbeddingProviderError (+3 more)

### Community 2 - "FastAPI Routes & App"
Cohesion: 0.06
Nodes (18): _error_response(), register_exception_handlers(), handle_config_error(), handle_embedding_error(), handle_llm_error(), handle_not_found(), handle_parsing_error(), handle_storage_error() (+10 more)

### Community 3 - "Workspace Async Service"
Cohesion: 0.06
Nodes (6): ChatSession, utc_now_iso(), SQLiteMetadataRepository, WorkspaceService, _prepare_user(), _prepare_user()

### Community 4 - "FastAPI Routes & App"
Cohesion: 0.10
Nodes (17): chat_stream(), chat_turn(), create_session(), delete_session(), get_session_messages(), list_sessions(), resume_turn(), get_health() (+9 more)

### Community 5 - "Document Parsing & Chunking"
Cohesion: 0.09
Nodes (6): DocumentParsingError, HybridDocumentParser, ParsedDocumentResult, EasyOCREngine, OCREngine, _suppress_easyocr_cpu_warnings()

### Community 6 - "Module Group 6"
Cohesion: 0.10
Nodes (6): check_ollama_status(), main(), test_embedding_latency(), test_llm_latency(), test_semantic_router_benchmarks(), test_weather_tool()

### Community 7 - "FastAPI Routes & App"
Cohesion: 0.08
Nodes (6): transcribe_audio(), delete_source(), upload_source(), UnsupportedMediaTypeError, WorkspaceError, IngestionService

### Community 8 - "React Workspace Shell & Sidebar"
Cohesion: 0.13
Nodes (29): baseHeaders(), buildUrl(), createSession(), deleteSession(), deleteSource(), downloadExportReport(), fetchHealth(), fetchSessionMessages() (+21 more)

### Community 9 - "Kaggle Tunnel & Demo Kit"
Cohesion: 0.10
Nodes (9): ensure_cloudflared_binary(), load_notebook_secret(), main(), print_gpu_diagnostics(), run_server_with_tunnel(), start_tunnel(), start_uvicorn_background(), stop_tunnel() (+1 more)

### Community 10 - "Whisper Speech-to-Text"
Cohesion: 0.12
Nodes (6): TranscriptionError, DualModeWhisperTranscriber, merge_utterances_into_segments(), RawTranscriptUtterance, SpeechToTextProvider, TranscriptResult

### Community 11 - "Module Group 11"
Cohesion: 0.15
Nodes (9): FlashcardArtifact, FlashcardItem, GeneratedReportContent, IntentDecision, OutlineSectionPlan, QuizArtifact, QuizQuestion, RelevanceGrade (+1 more)

### Community 13 - "Interactive Study & HITL Cards"
Cohesion: 0.15
Nodes (14): ExportReadyCard(), FlashcardDeck(), FlashcardDeckProps, OutlineApprovalCardProps, OPTION_LETTERS, QuizCard(), QuizCardProps, INTENT_LABELS (+6 more)

### Community 15 - "Kaggle Tunnel & Demo Kit"
Cohesion: 0.23
Nodes (5): _create_audio_lecture(), _create_digital_pdf(), _create_docx_table(), _create_scanned_ocr_pdf(), generate_demo_kit()

### Community 16 - "Frontend Typed API & SSE Client"
Cohesion: 0.15
Nodes (13): ExportReadyCardProps, AudioTranscribeResponse, ChatMessage, ExportedReportInfo, FlashcardItem, InterruptPayload, OutlineSectionPlan, QuizQuestion (+5 more)

### Community 17 - "DOCX & Markdown Exporter"
Cohesion: 0.27
Nodes (3): ExportedReport, ReportExporter, ReportSection

### Community 18 - "React Workspace Shell & Sidebar"
Cohesion: 0.24
Nodes (9): CitationInspector(), CitationInspectorProps, MessageItemProps, VoiceRecorderButton(), startRecording(), VoiceRecorderButtonProps, STARTER_PROMPTS, RetrievedCitation (+1 more)

### Community 19 - "StateGraph Routing & Compilation"
Cohesion: 0.29
Nodes (6): build_workspace_graph(), _route_after_artifact_retrieve(), _route_after_grade(), _route_after_human_review(), _route_after_router(), WorkspaceAgentState

### Community 20 - "React Workspace Shell & Sidebar"
Cohesion: 0.33
Nodes (8): setApiBaseUrl(), FolioSidebar(), handleSaveTunnel(), FolioSidebarProps, formatDuration(), ChatSession, HealthResponse, SourceDocument

## Knowledge Gaps
- **9 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `WorkspaceAgentRunner` connect `FastAPI DI & Exceptions` to `FastAPI Routes & App`, `FastAPI Routes & App`, `Workspace Async Service`, `Module Group 11`, `LangGraph Nodes & Schemas`, `DOCX & Markdown Exporter`?**
  _High betweenness centrality (0.070) - this node is a cross-community bridge._
- **Are the 11 inferred relationships involving `SQLiteMetadataRepository` (e.g. with `WorkspaceAgentRunner` and `WorkspaceToolset`) actually correct?**
  _`SQLiteMetadataRepository` has 11 INFERRED edges - model-reasoned connections that need verification._
- **Should `FastAPI Routes & App` be split into smaller, more focused modules?**
  _Cohesion score 0.05464989908399317 - nodes in this community are weakly interconnected._
- **Why does `WorkspaceAgentNodes` connect `LangGraph Nodes & Schemas` to `FastAPI Routes & App`, `FastAPI DI & Exceptions`, `Module Group 11`, `LangGraph Nodes & Schemas`, `DOCX & Markdown Exporter`, `StateGraph Routing & Compilation`, `LangGraph Nodes & Schemas`?**
  _High betweenness centrality (0.051) - this node is a cross-community bridge._
- **Are the 20 inferred relationships involving `IngestionService` (e.g. with `get_ingestion_service()` and `WorkspaceContainer`) actually correct?**
  _`IngestionService` has 20 INFERRED edges - model-reasoned connections that need verification._
- **Should `FastAPI DI & Exceptions` be split into smaller, more focused modules?**
  _Cohesion score 0.0504828797190518 - nodes in this community are weakly interconnected._
- **Why does `WorkspaceService` connect `Workspace Async Service` to `FastAPI Routes & App`, `FastAPI DI & Exceptions`, `Whisper Speech-to-Text`, `FastAPI Routes & App`?**
  _High betweenness centrality (0.050) - this node is a cross-community bridge._