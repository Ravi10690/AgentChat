"""
LLM factory — constructs the language model from a separate provider + model name.

Provider and model are kept distinct (never concatenated) so model names that
themselves contain slashes work unambiguously, e.g.:
  provider="nvidia"     model="meta/llama-3.1-nemotron-70b-instruct"
  provider="openrouter" model="deepseek/deepseek-r1"
  provider="ollama"     model="glm-5.1:cloud"
"""

import os
from langchain_core.language_models import BaseChatModel

DEFAULT_PROVIDER = "Nvidia"
DEFAULT_MODEL = "minimaxai/minimax-m3"


def create_llm(provider: str = DEFAULT_PROVIDER, model: str = DEFAULT_MODEL) -> BaseChatModel:
    """
    Instantiate an LLM from a provider id and a model name.

    Raises:
        ValueError: missing provider/model, unknown provider, or missing API key.
    """
    provider = (provider or "").strip().lower()
    model = (model or "").strip()
    if not provider or not model:
        raise ValueError(f"Both provider and model are required (got provider={provider!r}, model={model!r})")

    if provider == "openai":
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY not set")
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=model, api_key=api_key, streaming=True)

    if provider == "anthropic":
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY not set")
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model=model, api_key=api_key, streaming=True)

    if provider == "ollama":
        base_url = os.getenv("OLLAMA_BASE_URL")
        api_key  = os.getenv("OLLAMA_API_KEY", "")
        from langchain_ollama import ChatOllama
        kwargs: dict = {"model": model, "base_url": base_url}
        if api_key:
            kwargs["client_kwargs"] = {"headers": {"Authorization": f"Bearer {api_key}"}}
        return ChatOllama(**kwargs)

    if provider == "openrouter":
        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            raise ValueError("OPENROUTER_API_KEY not set")
        from langchain_openrouter import ChatOpenRouter
        return ChatOpenRouter(model=model, api_key=api_key, streaming=True)

    if provider == "nvidia":
        api_key = os.getenv("NVIDIA_API_KEY")
        if not api_key:
            raise ValueError("NVIDIA_API_KEY not set")
        from langchain_nvidia_ai_endpoints import ChatNVIDIA
        llm = ChatNVIDIA(
            model=model,
            api_key=api_key,
            temperature=1,
            top_p=0.95,
            max_completion_tokens=8192,
        )
        # NVIDIA serves models on demand: a cold model first returns HTTP 202
        # ("still loading") and the client polls until ready. The default poll
        # window is 60s, but a cold start can take several minutes, after which
        # the client raises TimeoutError (surfaced to the user as a 500). Raise
        # the poll timeout so cold starts wait out model loading instead.
        cold_start_timeout = float(os.getenv("NVIDIA_REQUEST_TIMEOUT", "300"))
        llm._client.timeout = cold_start_timeout
        llm._async_client.timeout = cold_start_timeout
        return llm

    raise ValueError(
        f"Unknown provider '{provider}'. Supported: openai, anthropic, ollama, openrouter, nvidia."
    )

if __name__ == "__main__":
    # smoke test the factoryollama
    import dotenv
    dotenv.load_dotenv(override=True)
    llm = create_llm()
    print(f"Created LLM: {llm}")
    print(llm.invoke([{"role": "user", "content": "Hello, world!"}]))