#!/usr/bin/env bash
# Start Redis + Ollama for local OmniFlow (cross-worker wait_event + LLM).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"
echo "Starting Redis + Ollama from $ROOT (docker-compose.dev.yml)..."
docker compose -f docker-compose.dev.yml up -d
echo "Done. Next:"
echo "  - REDIS_URL=redis://127.0.0.1:6379"
echo "  - OLLAMA_BASE_URL=http://127.0.0.1:11434"
echo "  - Pull model: docker exec -it omniflow_dev_ollama ollama pull qwen3.5:0.8b"
echo "  - Or set OPENAI_API_KEY in backend/.env for cloud LLM."
