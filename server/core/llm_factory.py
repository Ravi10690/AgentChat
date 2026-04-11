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
