#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# Agent Chatbot — quick-start script using uv
# Run:  chmod +x run.sh && ./run.sh
# ─────────────────────────────────────────────────────────────────────────────
set -e

# ── 1. Check uv is installed ─────────────────────────────────────────────────
if ! command -v uv &>/dev/null; then
    echo "📦 uv not found — installing..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    # Add to current shell
    export PATH="$HOME/.local/bin:$PATH"
fi

echo "✅ uv $(uv --version)"

# ── 2. Create .env if missing ─────────────────────────────────────────────────
if [ ! -f .env ]; then
    cp .env.example .env
    echo ""
    echo "⚠️  Created .env from .env.example"
    echo "   → Open .env and add your ANTHROPIC_API_KEY or OPENAI_API_KEY"
    echo "   → Then re-run this script"
    echo ""
    exit 1
fi

# Check at least one API key is set
if ! grep -q "ANTHROPIC_API_KEY=sk-" .env && ! grep -q "OPENAI_API_KEY=sk-" .env; then
    echo ""
    echo "⚠️  No API key found in .env"
    echo "   Set ANTHROPIC_API_KEY=sk-ant-... or OPENAI_API_KEY=sk-..."
    echo ""
    exit 1
fi

# ── 3. Sync dependencies ──────────────────────────────────────────────────────
echo "📦 Syncing dependencies with uv..."
uv sync

# ── 4. Run Chainlit ───────────────────────────────────────────────────────────
echo ""
echo "🚀 Starting Agent Chatbot at http://localhost:8000"
echo "   Press Ctrl+C to stop"
echo ""
uv run chainlit run app.py --host 0.0.0.0 --port 8000
