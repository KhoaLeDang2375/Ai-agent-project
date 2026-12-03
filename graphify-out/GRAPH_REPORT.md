# Graph Report - backend  (2026-12-03)

## Corpus Check
- Corpus is ~12,033 words - fits in a single context window. You may not need a graph.

## Summary
- 559 nodes · 1147 edges · 20 communities (13 shown, 7 thin omitted)
- Extraction: 86% EXTRACTED · 14% INFERRED · 0% AMBIGUOUS · INFERRED: 164 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- FastAPI Routes & App
- Vector Retrieval & Toolset
- LangGraph Nodes & Schemas
- Workspace Async Service
- StateGraph Routing & Compilation
- LangGraph Nodes & Schemas
- FastAPI DI & Exceptions
- FastAPI Routes & App
- Agent Runner & Web Search
- Whisper Speech-to-Text
- FastAPI Pydantic Schemas
- FastAPI DI & Exceptions
- FastAPI Routes & App
- FastAPI Routes & App
- Workspace Settings & Config
- FastAPI Routes & App

## God Nodes (most connected - your core abstractions)
1. `SQLiteMetadataRepository` - 32 edges
2. `IngestionService` - 31 edges
3. `WorkspaceService` - 31 edges
4. `WorkspaceAgentRunner` - 30 edges
5. `WorkspaceAgentNodes` - 30 edges
6. `WorkspaceContainer` - 25 edges
7. `ChromaVectorRepository` - 25 edges
8. `Settings` - 24 edges
9. `WorkspaceToolset` - 21 edges
10. `register_exception_handlers()` - 21 edges

## Surprising Connections (you probably didn't know these)
- `WorkspaceAgentRunner` --uses--> `Settings`  [INFERRED]
  agent/graph.py → core/config.py
- `WorkspaceAgentRunner` --uses--> `SQLiteMetadataRepository`  [INFERRED]
  agent/graph.py → infrastructure/db/sqlite_repo.py
- `WorkspaceAgentRunner` --uses--> `AgentLLMBackend`  [INFERRED]
  agent/graph.py → infrastructure/external/llm_provider.py
- `WorkspaceAgentRunner` --uses--> `GroqLLMProvider`  [INFERRED]
  agent/graph.py → infrastructure/external/llm_provider.py
- `WorkspaceAgentRunner` --uses--> `WebSearchProvider`  [INFERRED]
  agent/graph.py → infrastructure/external/web_search.py

## Import Cycles
- None detected.

## Communities (20 total, 7 thin omitted)

### Community 0 - "FastAPI Routes & App"
Cohesion: 0.05
Nodes (12): transcribe_audio(), delete_source(), upload_source(), PageOrSegment, SourceStatus, SourceType, utc_now_iso(), HybridDocumentParser (+4 more)

### Community 1 - "Vector Retrieval & Toolset"
Cohesion: 0.05
Nodes (8): WorkspaceToolset, ChildChunkRecord, format_mm_ss(), RetrievedContext, WebSearchProvider, ChromaVectorRepository, EmbeddingProvider, CrossEncoderRerankerProvider

### Community 2 - "LangGraph Nodes & Schemas"
Cohesion: 0.06
Nodes (11): WorkspaceAgentNodes, FlashcardArtifact, FlashcardItem, GeneratedReportContent, IntentDecision, OutlineSectionPlan, QuizArtifact, QuizQuestion (+3 more)

### Community 3 - "Workspace Async Service"
Cohesion: 0.07
Nodes (7): ChatMessage, ChatSession, SourceDocument, SQLiteMetadataRepository, WorkspaceService, _prepare_user(), _prepare_user()

### Community 4 - "StateGraph Routing & Compilation"
Cohesion: 0.08
Nodes (5): build_workspace_graph(), _route_after_artifact_retrieve(), _route_after_grade(), _route_after_human_review(), _route_after_router()

### Community 5 - "LangGraph Nodes & Schemas"
Cohesion: 0.08
Nodes (5): AgentLLMBackend, GroqLLMProvider, ExportedReport, ReportExporter, ReportSection

### Community 6 - "FastAPI DI & Exceptions"
Cohesion: 0.09
Nodes (20): _error_response(), register_exception_handlers(), handle_config_error(), handle_embedding_error(), handle_llm_error(), handle_not_found(), handle_parsing_error(), handle_storage_error() (+12 more)

### Community 8 - "FastAPI Routes & App"
Cohesion: 0.10
Nodes (9): get_app_settings(), get_container(), get_ingestion_service(), get_workspace_service(), WorkspaceContainer, get_settings(), Settings, create_app() (+1 more)

### Community 9 - "Agent Runner & Web Search"
Cohesion: 0.10
Nodes (3): WorkspaceAgentRunner, DuckDuckGoSearchProvider, WebSearchResult

### Community 10 - "Whisper Speech-to-Text"
Cohesion: 0.13
Nodes (5): DualModeWhisperTranscriber, merge_utterances_into_segments(), RawTranscriptUtterance, SpeechToTextProvider, TranscriptResult

### Community 11 - "FastAPI Pydantic Schemas"
Cohesion: 0.14
Nodes (9): AudioTranscribeResponse, ChatTurnRequest, CreateSessionRequest, DeleteResponse, ErrorResponse, HealthResponse, ResumeTurnRequest, SessionMessagesResponse (+1 more)

### Community 13 - "FastAPI Routes & App"
Cohesion: 0.17
Nodes (3): get_health(), get_source(), list_sources()

### Community 14 - "FastAPI Routes & App"
Cohesion: 0.22
Nodes (8): chat_stream(), chat_turn(), create_session(), delete_session(), get_session_messages(), list_sessions(), resume_turn(), ChatTurnResponse

## Knowledge Gaps
- **7 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `WorkspaceAgentRunner` connect `Agent Runner & Web Search` to `Vector Retrieval & Toolset`, `LangGraph Nodes & Schemas`, `Workspace Async Service`, `StateGraph Routing & Compilation`, `LangGraph Nodes & Schemas`, `FastAPI Routes & App`, `FastAPI DI & Exceptions`?**
  _High betweenness centrality (0.187) - this node is a cross-community bridge._
- **Are the 11 inferred relationships involving `SQLiteMetadataRepository` (e.g. with `WorkspaceAgentRunner` and `WorkspaceToolset`) actually correct?**
  _`SQLiteMetadataRepository` has 11 INFERRED edges - model-reasoned connections that need verification._
- **Should `FastAPI Routes & App` be split into smaller, more focused modules?**
  _Cohesion score 0.05084745762711865 - nodes in this community are weakly interconnected._
- **Why does `WorkspaceAgentNodes` connect `LangGraph Nodes & Schemas` to `Agent Runner & Web Search`, `StateGraph Routing & Compilation`, `LangGraph Nodes & Schemas`, `Vector Retrieval & Toolset`?**
  _High betweenness centrality (0.127) - this node is a cross-community bridge._
- **Are the 20 inferred relationships involving `IngestionService` (e.g. with `get_ingestion_service()` and `WorkspaceContainer`) actually correct?**
  _`IngestionService` has 20 INFERRED edges - model-reasoned connections that need verification._
- **Should `Vector Retrieval & Toolset` be split into smaller, more focused modules?**
  _Cohesion score 0.05200501253132832 - nodes in this community are weakly interconnected._
- **Why does `WorkspaceContainer` connect `FastAPI Routes & App` to `FastAPI Routes & App`, `Vector Retrieval & Toolset`, `Workspace Async Service`, `StateGraph Routing & Compilation`, `LangGraph Nodes & Schemas`, `Agent Runner & Web Search`, `Whisper Speech-to-Text`, `FastAPI DI & Exceptions`?**
  _High betweenness centrality (0.122) - this node is a cross-community bridge._