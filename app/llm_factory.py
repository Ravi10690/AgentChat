"""
LLM factory — constructs the language model from environment variables.

Supports Anthropic, OpenAI, and Ollama.  Add new providers here without
touching the rest of the application (Open/Closed Principle).
"""

import os
from typing import Literal

from langchain_core.language_models import BaseChatModel


def create_llm(
    provider: Literal["anthropic", "openai", "ollama"] = "ollama",
) -> BaseChatModel:
    """
    Instantiate an LLM based on the available API keys in the environment.

    Raises:
        ValueError: If no recognised API key is present.
    """
    if provider == "openai" and os.getenv("OPENAI_API_KEY"):
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=os.getenv("OPENAI_MODEL", "gpt-4o"),
            api_key=os.getenv("OPENAI_API_KEY"),
            streaming=True,
        )

    if provider == "ollama" and os.getenv("OLLAMA_API_KEY"):
        from langchain_ollama import ChatOllama
        return ChatOllama(
            model="glm-5.1:cloud",
            base_url="https://ollama.com",
            client_kwargs={
                "headers": {
                    "Authorization": "Bearer " + os.getenv("OLLAMA_API_KEY"),
                }
            },
        )

    raise ValueError(
        "No LLM API key found.\n"
        "Set ANTHROPIC_API_KEY or OPENAI_API_KEY in your .env file."
    )
