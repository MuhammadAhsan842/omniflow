#!/bin/bash
# OmniFlow Frontend Startup Script

cd /home/muhammad/Desktop/omniflow/frontend

echo "🎨 Starting OmniFlow Frontend Server..."
echo ""

# Check if node_modules exists, if not install
if [ ! -d "node_modules" ]; then
    echo "📦 Installing dependencies..."
    npm install
    echo ""
fi

# Display startup information
echo "✅ Environment configured"
echo "⚡ Framework: Next.js 15"
echo "📍 URL: http://localhost:3000"
echo "🎨 Login page: http://localhost:3000/login"
echo "📊 Dashboard: http://localhost:3000/dashboard"
echo ""
echo "Press Ctrl+C to stop the server"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Start the development server
npm run dev
