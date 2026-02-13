# Changelog

All notable changes to this project are documented in this file.  
This project follows a simple versioning approach (v1, v2, ...).

---

## [v0] - 2026-02-13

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
