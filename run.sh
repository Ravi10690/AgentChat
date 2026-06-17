#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# Agent Chatbot — quick-start script
#
# Starts:
#   • FastAPI backend  on http://localhost:8000
#   • React dev server on http://localhost:5173  (proxies /api → 8000)
#
# Run:  chmod +x run.sh && ./run.sh
# ─────────────────────────────────────────────────────────────────────────────
set -e

# ── 1. uv ────────────────────────────────────────────────────────────────────
if ! command -v uv &>/dev/null; then
    echo "📦 uv not found — installing..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.local/bin:$PATH"
fi
echo "✅ uv $(uv --version)"

# ── 2. .env ──────────────────────────────────────────────────────────────────
if [ ! -f .env ]; then
    cp .env.example .env
    echo ""
    echo "⚠️  Created .env from .env.example"
    echo "   → Open .env and add your API key, then re-run"
    echo ""
    exit 1
fi

# ── 3. Python dependencies ───────────────────────────────────────────────────
echo "📦 Syncing Python dependencies..."
uv sync

# ── 4. Node dependencies ─────────────────────────────────────────────────────
if ! command -v node &>/dev/null; then
    echo "❌ Node.js not found — install from https://nodejs.org (LTS recommended)"
    exit 1
fi

echo "📦 Installing frontend dependencies..."
cd frontend
npm install --silent
cd ..

# ── 5. Launch ────────────────────────────────────────────────────────────────
echo ""
echo "🚀 Starting Agent Chatbot"
echo "   Backend : http://localhost:8000"
echo "   Frontend: http://localhost:5173  ← open this in your browser"
echo "   Press Ctrl+C to stop both servers"
echo ""

# Start backend in background
uv run uvicorn server.main:app --reload --reload-dir server --reload-dir agent --port 8000 &
BACKEND_PID=$!

# Start frontend dev server in foreground
cd frontend
npm run dev

# Kill backend when frontend exits
kill $BACKEND_PID 2>/dev/null || true
