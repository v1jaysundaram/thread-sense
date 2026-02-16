# Changelog

All notable changes to this project are documented in this file.  
This project follows a simple versioning approach (v1, v2, ...).

---

## [v3] - 2026-02-16

### Added
- Introduce URL normalization helper to automatically append `.json`.
- Refactor workflow into two LangGraph nodes:
  - `extract_thread_data`
  - `summarize_thread`
- Extract comment `score` (net upvotes) along with text.
- Store structured comment metadata in state (`scored_comments`).
- Implement signal-aware filtering:
  - Sort comments by score (descending)
  - Retain top 50% for analysis.
- Upgrade prompt to support adaptive structured responses:
  - Brief Overview
  - Key Insights
  - Important Perspectives
  - Actionable Takeaway (when relevant)

### Changed
- Move from raw comment ingestion to signal-weighted context selection.
- Improve separation between data extraction and LLM reasoning.

---

## [v2] - 2026-02-16

### Added
- Migrate notebook-based implementation to standalone `.py` file.
- Introduce LangGraph workflow structure.
- Implement single-node graph (`analyze_thread`) combining:
  - Reddit ingestion
  - Comment extraction
  - LLM summarization
- Standardize project execution via graph invocation.
- Add LangSmith for observability.

### Changed
- Transition from notebook execution to modular Python script.
- Wrap full pipeline inside LangGraph state-based workflow.

---

## [v1] - 2026-02-13

### Added
- Initialize `thread-sense` project structure.
- Implement Reddit ingestion using public `.json` endpoint.
- Create recursive extractor to parse:
  - Thread title
  - Post description (selftext)
  - All nested comments (flattened list)
- Integrate basic LLM summarization using `ChatOpenAI`.
- Introduce simple prompt template to:
  - Accept user query
  - Inject title, description, and comments
  - Generate structured summary output.