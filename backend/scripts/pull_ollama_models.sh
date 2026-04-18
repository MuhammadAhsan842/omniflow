#!/usr/bin/env bash
# Pull models expected by OmniFlow defaults (config: OLLAMA_MODEL, OLLAMA_EMBEDDING_MODEL).
set -euo pipefail

CHAT="${OLLAMA_MODEL:-qwen3.5:2b}"
EMBED="${OLLAMA_EMBEDDING_MODEL:-qwen3-embedding:0.6b}"

echo "==> Pulling chat model: $CHAT (may be large / slow)"
ollama pull "$CHAT"

echo "==> Pulling embedding model: $EMBED"
ollama pull "$EMBED"

echo "==> Done. Installed models:"
ollama list
