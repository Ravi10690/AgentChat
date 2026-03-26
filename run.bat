@echo off
REM ─────────────────────────────────────────────────────────────────────────────
REM Agent Chatbot — quick-start script for Windows using uv
REM ─────────────────────────────────────────────────────────────────────────────

REM ── 1. Check uv ──────────────────────────────────────────────────────────────
where uv >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo [*] uv not found. Installing via pip...
    pip install uv
)

uv --version

REM ── 2. Create .env if missing ─────────────────────────────────────────────────
if not exist .env (
    copy .env.example .env
    echo.
    echo [!] Created .env from .env.example
    echo     Open .env and add your ANTHROPIC_API_KEY or OPENAI_API_KEY
    echo     Then re-run this script.
    echo.
    pause
    exit /b 1
)

REM ── 3. Sync dependencies ──────────────────────────────────────────────────────
echo [*] Syncing dependencies with uv...
uv sync

REM ── 4. Run Chainlit ───────────────────────────────────────────────────────────
echo.
echo [*] Starting Agent Chatbot at http://localhost:8000
echo     Press Ctrl+C to stop
echo.
uv run chainlit run app.py --host 0.0.0.0 --port 8000
