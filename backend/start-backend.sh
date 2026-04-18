#!/bin/bash
# OmniFlow Backend Startup Script

cd /home/muhammad/Desktop/omniflow/backend

echo "🚀 Starting OmniFlow Backend Server..."
echo ""

# Activate virtual environment
. ./venv/bin/activate

# Check if .env exists, if not create from example
if [ ! -f .env ]; then
    echo "📝 Creating .env from .env.example..."
    cp .env.example .env
fi

# Display startup information
echo "✅ Virtual environment activated"
echo "🔧 Framework: FastAPI 0.109.0"
echo "📍 URL: http://localhost:8000"
echo "📚 API Docs: http://localhost:8000/docs"
echo "🔄 ReDoc: http://localhost:8000/redoc"
echo ""
echo "Press Ctrl+C to stop the server"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Start the server
python -m uvicorn src.main:app --host 0.0.0.0 --port 8000 --reload
