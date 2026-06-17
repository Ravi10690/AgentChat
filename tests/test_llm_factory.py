import os
import pytest
from unittest.mock import patch, MagicMock


def test_openrouter_raises_without_api_key(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    from server.core.llm_factory import create_llm
    with pytest.raises(ValueError, match="OPENROUTER_API_KEY not set"):
        create_llm("openrouter", "deepseek/deepseek-r1")


def test_openrouter_instantiates_with_api_key(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    mock_llm = MagicMock()
    mock_cls = MagicMock(return_value=mock_llm)
    with patch.dict("sys.modules", {"langchain_openrouter": MagicMock(ChatOpenRouter=mock_cls)}):
        # Force reimport by removing cached module
        import importlib
        import server.core.llm_factory as factory
        importlib.reload(factory)
        # Model name keeps its slashes — provider is passed separately
        result = factory.create_llm("openrouter", "deepseek/deepseek-r1")
    mock_cls.assert_called_once_with(
        model="deepseek/deepseek-r1",
        api_key="test-key",
        streaming=True,
    )
    assert result is mock_llm


def test_unknown_provider_raises():
    from server.core.llm_factory import create_llm
    with pytest.raises(ValueError, match="Unknown provider 'bogus'"):
        create_llm("bogus", "some-model")


def test_missing_model_raises():
    from server.core.llm_factory import create_llm
    with pytest.raises(ValueError, match="Both provider and model are required"):
        create_llm("openai", "")


def test_missing_provider_raises():
    from server.core.llm_factory import create_llm
    with pytest.raises(ValueError, match="Both provider and model are required"):
        create_llm("", "gpt-4o")
