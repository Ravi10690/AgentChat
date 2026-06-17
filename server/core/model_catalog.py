"""
Persistent model catalogue (providers + models) edited from the UI.

Stored as JSON at the repo root so edits survive restarts and are shared across
every browser/client hitting this backend — the single source of truth for the
model selector. If the file is absent, built-in DEFAULT_PROVIDERS are returned
(and the file is written on the first save).
"""

import json
from pathlib import Path

from agent.logger import get_logger

log = get_logger("server.model_catalog")

CATALOG_PATH = Path(__file__).parent.parent.parent / "model_catalog.json"

# Seed catalogue — mirrors frontend/src/config/models.ts defaults.
DEFAULT_PROVIDERS: list[dict] = [
    {"id": "openai", "label": "OpenAI", "color": "#10a37f", "models": [
        {"id": "gpt-4o",      "label": "GPT-4o"},
        {"id": "gpt-4o-mini", "label": "GPT-4o mini"},
        {"id": "gpt-4-turbo", "label": "GPT-4 Turbo"},
        {"id": "o3-mini",     "label": "o3 mini"},
    ]},
    {"id": "anthropic", "label": "Anthropic", "color": "#d4714e", "models": [
        {"id": "claude-opus-4-6",   "label": "Claude Opus 4.6"},
        {"id": "claude-sonnet-4-6", "label": "Claude Sonnet 4.6"},
        {"id": "claude-haiku-4-5",  "label": "Claude Haiku 4.5"},
    ]},
    {"id": "ollama", "label": "Ollama", "color": "#7c6af7", "models": [
        {"id": "glm-5.1:cloud", "label": "GLM 5.1 Cloud"},
        {"id": "llama3.2",      "label": "Llama 3.2"},
        {"id": "llama3.1",      "label": "Llama 3.1"},
        {"id": "mistral",       "label": "Mistral"},
        {"id": "codellama",     "label": "Code Llama"},
        {"id": "qwen2.5",       "label": "Qwen 2.5"},
    ]},
    {"id": "nvidia", "label": "NVIDIA", "color": "#76b900", "models": [
        {"id": "nvidia/llama-3.3-nemotron-super-49b-v1",  "label": "Nemotron Super 49B"},
        {"id": "nvidia/nemotron-3-super-120b-a12b",       "label": "Nemotron 3 Super 120B"},
        {"id": "nvidia/nvidia-nemotron-nano-9b-v2",       "label": "Nemotron Nano 9B"},
        {"id": "minimaxai/minimax-m3",                    "label": "MiniMax M3"},
        {"id": "meta/llama-3.3-70b-instruct",             "label": "Llama 3.3 70B"},
        {"id": "meta/llama-3.1-405b-instruct",            "label": "Llama 3.1 405B"},
        {"id": "nv-mistralai/mistral-nemo-12b-instruct",  "label": "Mistral NeMo 12B"},
    ]},
    {"id": "openrouter", "label": "OpenRouter", "color": "#6366f1", "models": [
        {"id": "deepseek/deepseek-r1",        "label": "DeepSeek R1"},
        {"id": "meta-llama/llama-4-scout",    "label": "Llama 4 Scout"},
        {"id": "google/gemini-2.5-pro",       "label": "Gemini 2.5 Pro"},
        {"id": "anthropic/claude-sonnet-4-5", "label": "Claude Sonnet 4.5"},
        {"id": "mistralai/mistral-small-3.2", "label": "Mistral Small 3.2"},
        {"id": "qwen/qwen3-235b-a22b",        "label": "Qwen3 235B"},
    ]},
]


def load_catalog() -> list[dict]:
    """Return the persisted catalogue, or the built-in defaults if none exists."""
    if CATALOG_PATH.exists():
        try:
            return json.loads(CATALOG_PATH.read_text())
        except Exception as exc:
            log.warning("Failed to read %s: %s — falling back to defaults", CATALOG_PATH.name, exc)
    return DEFAULT_PROVIDERS


def save_catalog(providers: list[dict]) -> None:
    """Persist the full catalogue to disk."""
    CATALOG_PATH.write_text(json.dumps(providers, indent=2))
    log.info("Saved model catalogue (%d providers) → %s", len(providers), CATALOG_PATH.name)
