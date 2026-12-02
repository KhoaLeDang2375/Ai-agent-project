# Graph Report - backend  (2026-12-02)

## Corpus Check
- Corpus is ~9,300 words - fits in a single context window. You may not need a graph.

## Summary
- 416 nodes · 780 edges · 18 communities (9 shown, 9 thin omitted)
- Extraction: 88% EXTRACTED · 12% INFERRED · 0% AMBIGUOUS · INFERRED: 91 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- LangGraph Nodes & Schemas
- Core Module Dependencies
- Vector Retrieval & Toolset
- SQLite Metadata & Models
- Document Parsing & Chunking
- Whisper Speech-to-Text
- Agent Runner & Web Search
- Groq LLM Provider
- Domain Exception Hierarchy
- Ingestion Service & EasyOCR
- StateGraph Routing & Compilation
- Workspace Settings & Config
- DOCX & Markdown Exporter
- E5 Embedding Provider

## God Nodes (most connected - your core abstractions)
1. `WorkspaceAgentNodes` - 30 edges
2. `SQLiteMetadataRepository` - 27 edges
3. `WorkspaceAgentRunner` - 24 edges
4. `IngestionService` - 24 edges
5. `WorkspaceToolset` - 21 edges
6. `ChromaVectorRepository` - 21 edges
7. `WorkspaceAgentState` - 20 edges
8. `Settings` - 19 edges
9. `GroqLLMProvider` - 14 edges
10. `SourceDocument` - 13 edges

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

## Communities (18 total, 9 thin omitted)

### Community 0 - "LangGraph Nodes & Schemas"
Cohesion: 0.06
Nodes (11): WorkspaceAgentNodes, FlashcardArtifact, FlashcardItem, GeneratedReportContent, IntentDecision, OutlineSectionPlan, QuizArtifact, QuizQuestion (+3 more)

### Community 2 - "Vector Retrieval & Toolset"
Cohesion: 0.07
Nodes (6): WorkspaceToolset, RetrievedContext, WebSearchProvider, ChromaVectorRepository, EmbeddingProvider, CrossEncoderRerankerProvider

### Community 3 - "SQLite Metadata & Models"
Cohesion: 0.09
Nodes (8): ChatMessage, ChatSession, format_mm_ss(), SourceDocument, SourceStatus, SourceType, utc_now_iso(), SQLiteMetadataRepository

### Community 4 - "Document Parsing & Chunking"
Cohesion: 0.08
Nodes (6): ChildChunkRecord, PageOrSegment, HybridDocumentParser, ParsedDocumentResult, OCREngine, HierarchicalChunker

### Community 5 - "Whisper Speech-to-Text"
Cohesion: 0.13
Nodes (5): DualModeWhisperTranscriber, merge_utterances_into_segments(), RawTranscriptUtterance, SpeechToTextProvider, TranscriptResult

### Community 6 - "Agent Runner & Web Search"
Cohesion: 0.10
Nodes (3): WorkspaceAgentRunner, DuckDuckGoSearchProvider, WebSearchResult

### Community 8 - "Domain Exception Hierarchy"
Cohesion: 0.13
Nodes (9): ConfigurationError, DocumentNotFoundError, DocumentParsingError, EmbeddingProviderError, LLMProviderError, StorageError, TranscriptionError, UnsupportedMediaTypeError (+1 more)

### Community 10 - "StateGraph Routing & Compilation"
Cohesion: 0.14
Nodes (5): build_workspace_graph(), _route_after_artifact_retrieve(), _route_after_grade(), _route_after_human_review(), _route_after_router()

### Community 12 - "DOCX & Markdown Exporter"
Cohesion: 0.22
Nodes (3): ExportedReport, ReportExporter, ReportSection

## Knowledge Gaps
- **9 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `WorkspaceAgentRunner` connect `Agent Runner & Web Search` to `LangGraph Nodes & Schemas`, `Vector Retrieval & Toolset`, `SQLite Metadata & Models`, `Groq LLM Provider`, `StateGraph Routing & Compilation`, `Workspace Settings & Config`, `DOCX & Markdown Exporter`, `E5 Embedding Provider`?**
  _High betweenness centrality (0.237) - this node is a cross-community bridge._
- **Are the 13 inferred relationships involving `WorkspaceAgentNodes` (e.g. with `build_workspace_graph()` and `WorkspaceAgentRunner`) actually correct?**
  _`WorkspaceAgentNodes` has 13 INFERRED edges - model-reasoned connections that need verification._
- **Should `LangGraph Nodes & Schemas` be split into smaller, more focused modules?**
  _Cohesion score 0.06328320802005012 - nodes in this community are weakly interconnected._
- **Why does `IngestionService` connect `Ingestion Service & EasyOCR` to `Core Module Dependencies`, `Vector Retrieval & Toolset`, `SQLite Metadata & Models`, `Document Parsing & Chunking`, `Whisper Speech-to-Text`, `Domain Exception Hierarchy`, `Workspace Settings & Config`, `E5 Embedding Provider`?**
  _High betweenness centrality (0.199) - this node is a cross-community bridge._
- **Are the 9 inferred relationships involving `SQLiteMetadataRepository` (e.g. with `WorkspaceAgentRunner` and `WorkspaceToolset`) actually correct?**
  _`SQLiteMetadataRepository` has 9 INFERRED edges - model-reasoned connections that need verification._
- **Should `Core Module Dependencies` be split into smaller, more focused modules?**
  _Cohesion score 0.06980392156862746 - nodes in this community are weakly interconnected._
- **Why does `WorkspaceAgentNodes` connect `LangGraph Nodes & Schemas` to `Vector Retrieval & Toolset`, `Agent Runner & Web Search`, `Groq LLM Provider`, `StateGraph Routing & Compilation`, `DOCX & Markdown Exporter`?**
  _High betweenness centrality (0.168) - this node is a cross-community bridge._