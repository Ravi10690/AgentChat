# OpenRouter Provider Integration

**Date:** 2026-04-11  
**Status:** Approved

## Overview

Add OpenRouter as a first-class provider alongside OpenAI, Anthropic, and Ollama. Uses the `langchain_openrouter` package (already installed) with a curated set of default models shown in the model selector.

## Backend

**File:** `server/core/llm_factory.py`

Add an `openrouter` branch in `create_llm()`:

```python
if provider == "openrouter":
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise ValueError("OPENROUTER_API_KEY not set")
    from langchain_openrouter import ChatOpenRouter
    return ChatOpenRouter(model=model_name, api_key=api_key, streaming=True)
```

Model ID format follows the existing convention: `openrouter/<openrouter-model-id>`. The factory strips the `openrouter` prefix and passes the remainder (e.g. `deepseek/deepseek-r1`) as `model_name` to `ChatOpenRouter`.

Update the docstring and the error message to include `openrouter` in the supported providers list.

## Frontend

**File:** `frontend/src/config/models.ts`

Add an OpenRouter provider entry with color `#6366f1` and the following curated models:

| Label | Model ID |
|---|---|
| DeepSeek R1 | `openrouter/deepseek/deepseek-r1` |
| Llama 4 Scout | `openrouter/meta-llama/llama-4-scout` |
| Gemini 2.5 Pro | `openrouter/google/gemini-2.5-pro` |
| Claude Sonnet 4.5 | `openrouter/anthropic/claude-sonnet-4-5` |
| Mistral Small 3.2 | `openrouter/mistralai/mistral-small-3.2` |
| Qwen3 235B | `openrouter/qwen/qwen3-235b-a22b` |

No changes needed to the store, ModelsTab, or model selector — the provider list is dynamic and the new entry flows through automatically.

## Environment

**File:** `.env.example`

Add:
```
OPENROUTER_API_KEY=   # OpenRouter API key — https://openrouter.ai/keys
```

## Scope

- No new packages required (`langchain_openrouter` already in `pyproject.toml`)
- No UI changes — existing provider/model management UI handles OpenRouter automatically
- No streaming changes — `ChatOpenRouter` supports `streaming=True`
