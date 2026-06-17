# OpenRouter Provider Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add OpenRouter as a provider in both the backend LLM factory and the frontend model selector, with a curated set of default models.

**Architecture:** The backend `create_llm()` function parses a `provider/model-name` string — we add an `openrouter` branch that strips the prefix and passes the rest to `ChatOpenRouter`. The frontend `models.ts` file gets a new provider entry that flows into the existing model selector and settings UI automatically.

**Tech Stack:** Python · `langchain_openrouter.ChatOpenRouter` · TypeScript · Zustand store

---

## Files

| Action | Path | Purpose |
|--------|------|---------|
| Modify | `server/core/llm_factory.py` | Add `openrouter` provider branch |
| Modify | `frontend/src/config/models.ts` | Add OpenRouter provider + curated models |
| Modify | `.env.example` | Document `OPENROUTER_API_KEY` |
| Create | `tests/test_llm_factory.py` | Unit tests for `create_llm()` provider dispatch |

---

### Task 1: Test and implement the OpenRouter backend branch

**Files:**
- Create: `tests/test_llm_factory.py`
- Modify: `server/core/llm_factory.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_llm_factory.py`:

```python
import os
import pytest
from unittest.mock import patch, MagicMock


def test_openrouter_raises_without_api_key(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    from server.core.llm_factory import create_llm
    with pytest.raises(ValueError, match="OPENROUTER_API_KEY not set"):
        create_llm("openrouter/deepseek/deepseek-r1")


def test_openrouter_instantiates_with_api_key(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    mock_llm = MagicMock()
    mock_cls = MagicMock(return_value=mock_llm)
    with patch.dict("sys.modules", {"langchain_openrouter": MagicMock(ChatOpenRouter=mock_cls)}):
        # Force reimport by removing cached module
        import importlib
        import server.core.llm_factory as factory
        importlib.reload(factory)
        result = factory.create_llm("openrouter/deepseek/deepseek-r1")
    mock_cls.assert_called_once_with(
        model="deepseek/deepseek-r1",
        api_key="test-key",
        streaming=True,
    )
    assert result is mock_llm


def test_unknown_provider_raises():
    from server.core.llm_factory import create_llm
    with pytest.raises(ValueError, match="Unknown provider 'bogus'"):
        create_llm("bogus/some-model")


def test_invalid_format_raises():
    from server.core.llm_factory import create_llm
    with pytest.raises(ValueError, match="Invalid model format"):
        create_llm("no-slash-here")
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd /home/ravi-ahuja/Projects/agent-chatbot
uv run pytest tests/test_llm_factory.py -v
```

Expected: `test_openrouter_raises_without_api_key` and `test_openrouter_instantiates_with_api_key` FAIL with `ValueError` not matching or wrong branch. `test_unknown_provider_raises` and `test_invalid_format_raises` may already pass.

- [ ] **Step 3: Add the openrouter branch to llm_factory.py**

In `server/core/llm_factory.py`, replace the final `raise ValueError(...)` with the openrouter block followed by the raise. Also update the docstring and error message:

```python
"""
LLM factory — constructs the language model from a "provider/model-name" string.

Supported formats:
  openai/gpt-4o
  anthropic/claude-sonnet-4-6
  ollama/llama3.2
  openrouter/deepseek/deepseek-r1
"""

import os
from langchain_core.language_models import BaseChatModel

DEFAULT_MODEL = "ollama/glm-5.1:cloud"


def create_llm(model: str = DEFAULT_MODEL) -> BaseChatModel:
    """
    Instantiate an LLM from a "provider/model-name" string.

    Raises:
        ValueError: unknown provider or missing API key.
    """
    provider, _, model_name = model.partition("/")
    if not model_name:
        raise ValueError(f"Invalid model format '{model}' — expected 'provider/model-name'")

    if provider == "openai":
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY not set")
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=model_name, api_key=api_key, streaming=True)

    if provider == "anthropic":
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY not set")
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model=model_name, api_key=api_key, streaming=True)

    if provider == "ollama":
        base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        api_key  = os.getenv("OLLAMA_API_KEY", "")
        from langchain_ollama import ChatOllama
        kwargs: dict = {"model": model_name, "base_url": base_url}
        if api_key:
            kwargs["client_kwargs"] = {"headers": {"Authorization": f"Bearer {api_key}"}}
        return ChatOllama(**kwargs)

    if provider == "openrouter":
        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            raise ValueError("OPENROUTER_API_KEY not set")
        from langchain_openrouter import ChatOpenRouter
        return ChatOpenRouter(model=model_name, api_key=api_key, streaming=True)

    raise ValueError(
        f"Unknown provider '{provider}'. Supported: openai, anthropic, ollama, openrouter."
    )
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
uv run pytest tests/test_llm_factory.py -v
```

Expected: all 4 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add tests/test_llm_factory.py server/core/llm_factory.py
git commit -m "feat: add OpenRouter provider to LLM factory"
```

---

### Task 2: Add OpenRouter to the frontend model catalogue

**Files:**
- Modify: `frontend/src/config/models.ts`

- [ ] **Step 1: Add the OpenRouter provider entry**

Replace the contents of `frontend/src/config/models.ts`:

```typescript
export interface Model {
  id: string
  label: string
}

export interface Provider {
  id: string
  label: string
  color: string
  models: Model[]
}

const PROVIDERS: Provider[] = [
  {
    id: 'openai', label: 'OpenAI', color: '#10a37f',
    models: [
      { id: 'openai/gpt-4o',      label: 'GPT-4o'      },
      { id: 'openai/gpt-4o-mini', label: 'GPT-4o mini' },
      { id: 'openai/gpt-4-turbo', label: 'GPT-4 Turbo' },
      { id: 'openai/o3-mini',     label: 'o3 mini'     },
    ],
  },
  {
    id: 'anthropic', label: 'Anthropic', color: '#d4714e',
    models: [
      { id: 'anthropic/claude-opus-4-6',   label: 'Claude Opus 4.6'   },
      { id: 'anthropic/claude-sonnet-4-6', label: 'Claude Sonnet 4.6' },
      { id: 'anthropic/claude-haiku-4-5',  label: 'Claude Haiku 4.5'  },
    ],
  },
  {
    id: 'ollama', label: 'Ollama', color: '#7c6af7',
    models: [
      { id: 'ollama/glm-5.1:cloud', label: 'GLM 5.1 Cloud' },
      { id: 'ollama/llama3.2',      label: 'Llama 3.2'     },
      { id: 'ollama/llama3.1',      label: 'Llama 3.1'     },
      { id: 'ollama/mistral',       label: 'Mistral'        },
      { id: 'ollama/codellama',     label: 'Code Llama'     },
      { id: 'ollama/qwen2.5',       label: 'Qwen 2.5'       },
    ],
  },
  {
    id: 'openrouter', label: 'OpenRouter', color: '#6366f1',
    models: [
      { id: 'openrouter/deepseek/deepseek-r1',          label: 'DeepSeek R1'       },
      { id: 'openrouter/meta-llama/llama-4-scout',      label: 'Llama 4 Scout'     },
      { id: 'openrouter/google/gemini-2.5-pro',         label: 'Gemini 2.5 Pro'    },
      { id: 'openrouter/anthropic/claude-sonnet-4-5',   label: 'Claude Sonnet 4.5' },
      { id: 'openrouter/mistralai/mistral-small-3.2',   label: 'Mistral Small 3.2' },
      { id: 'openrouter/qwen/qwen3-235b-a22b',          label: 'Qwen3 235B'        },
    ],
  },
]

export default PROVIDERS
```

- [ ] **Step 2: Verify TypeScript compiles**

```bash
cd /home/ravi-ahuja/Projects/agent-chatbot/frontend
npm run build 2>&1 | tail -10
```

Expected: build succeeds with no type errors.

- [ ] **Step 3: Commit**

```bash
git add frontend/src/config/models.ts
git commit -m "feat: add OpenRouter provider with curated models to frontend catalogue"
```

---

### Task 3: Document the environment variable

**Files:**
- Modify: `.env.example`

- [ ] **Step 1: Add OPENROUTER_API_KEY to .env.example**

Open `.env.example` and add the following line in the API keys section (after the existing provider keys):

```
OPENROUTER_API_KEY=   # OpenRouter API key — https://openrouter.ai/keys
```

- [ ] **Step 2: Commit**

```bash
git add .env.example
git commit -m "docs: add OPENROUTER_API_KEY to .env.example"
```
