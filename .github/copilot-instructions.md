# AI Coding Agent Instructions

## Project Overview
This is a Python-based AI Assistant application using **Chainlit** for the UI, **Flask** for a sidecar API, and **PostgreSQL** for data storage (including Vector Search via `pgvector`).
The system uses **BGE-M3** for embeddings and **OpenAI** for LLM processing.

## Architecture & Core Components
- **`app.py` / `app_notes.py`**: Main Chainlit application entry points. Handles UI rendering and user interaction.
- **`api_server.py`**: Flask API server (Port 8001) for external integrations and custom UI element callbacks.
- **`core_logic.py`**: Central business logic engine. Decouples logic from the UI to allow API-only usage.
- **`data_layer_postgres.py`**: Unified data access layer for PostgreSQL. Handles Users, Tasks, Notes, and Vector operations.
- **`bge_embeddings.py`**: Wrapper for BGE-M3 embeddings. **ALWAYS** use this instead of OpenAI embeddings.
- **`postgres_utils.py`**: Database connection pooling and utility functions.

## Critical Workflows & Commands
- **Running the App**:
  - **Preferred**: `.\start_utf8.ps1` (Sets `PYTHONUTF8=1` to avoid encoding issues).
  - **Manual**: `chainlit run app_notes.py -w` (Ensure `PYTHONUTF8=1` env var is set).
- **Database Migration**:
  - See `README_POSTGRESQL_MIGRATION.md`.
  - Use `migrate_to_postgres.py` for moving data from SQLite/ChromaDB.
- **Testing**:
  - `pytest` for unit tests (e.g., `test_api_chat.py`).

## Coding Conventions & Patterns
- **Modularization**: Keep logic out of `app.py`. Put business logic in `core_logic.py` or specific managers (`task_manager.py`, `note_manager.py`).
- **Database Access**:
  - **DO NOT** use `sqlite3` or `chromadb` directly. Use `data_layer_postgres.py`.
  - Use `get_postgres_connection_string()` from `postgres_utils.py`.
- **Embeddings**:
  - Import `get_bge_embeddings` from `bge_embeddings.py`.
  - **DO NOT** instantiate `OpenAIEmbeddings` or `HuggingFaceEmbeddings` directly in application code.
- **Async/Sync**:
  - Chainlit is async. Ensure database calls are handled correctly (often sync calls wrapped or using async drivers if available, but currently `psycopg2` sync is used in `data_layer_postgres.py`).
- **Encoding**:
  - Always handle file I/O with `encoding='utf-8'`.
  - Be aware of `cp1252` defaults on Windows; use `PYTHONUTF8=1`.

## Common Issues & Fixes
- **Font/Encoding Errors**: If seeing mojibake or font issues with Vietnamese, ensure the environment is running with UTF-8 mode enabled (`start_utf8.ps1`).
- **Matplotlib/Plotting**: If generating charts, ensure a font supporting Vietnamese is set (e.g., Arial, Roboto) to avoid tofu characters.
- **PyTorch/HuggingFace**: Conflicts can occur. Use the dedicated `bge_embeddings.py` wrapper which handles initialization safely.

## Key Directories
- `public/files`: Storage for uploaded/generated files.
- `user_data`: Legacy data storage (mostly migrated).
