import pytest

from nudge.sql_agent import llm as llm_mod

ENV = ("NUDGE_LLM_PROVIDER", "NUDGE_LLM_MODEL", "GEMINI_API_KEY", "NUDGE_LLM_BASE_URL", "NUDGE_LLM_API_KEY",
       "AWS_BEARER_TOKEN_BEDROCK", "AWS_REGION")


@pytest.fixture(autouse=True)
def clean_env(monkeypatch, tmp_path):
    for k in ENV:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(llm_mod, "ENV_FILE", tmp_path / ".env")  # no real .env in tests


def test_gemini_when_key_present(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    m = llm_mod.get_llm()
    assert type(m).__name__ == "ChatOpenAI"
    assert "generativelanguage.googleapis.com" in str(m.openai_api_base)
    assert llm_mod.model_name(m) == llm_mod.DEFAULT_GEMINI_MODEL


def test_ollama_without_key():
    assert type(llm_mod.get_llm()).__name__ == "ChatOllama"


def test_explicit_provider_wins(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("NUDGE_LLM_PROVIDER", "ollama")
    assert type(llm_mod.get_llm()).__name__ == "ChatOllama"


def test_dotenv_file_is_read(monkeypatch, tmp_path):
    (tmp_path / ".env").write_text("# comment\nGEMINI_API_KEY=from-file\n", encoding="utf-8")
    assert type(llm_mod.get_llm()).__name__ == "ChatOpenAI"


def test_bedrock_explicit(monkeypatch):
    monkeypatch.setenv("NUDGE_LLM_PROVIDER", "bedrock")
    monkeypatch.setenv("AWS_BEARER_TOKEN_BEDROCK", "test-token")
    monkeypatch.setenv("AWS_REGION", "us-west-2")
    m = llm_mod.get_llm()
    assert type(m).__name__ == "ChatOpenAI"
    assert "bedrock-mantle.us-west-2.api.aws" in str(m.openai_api_base)
    assert llm_mod.model_name(m) == llm_mod.DEFAULT_BEDROCK_MODEL


def test_gemini_preferred_over_bedrock_when_both_keys(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.setenv("AWS_BEARER_TOKEN_BEDROCK", "b")
    assert llm_mod.choose_provider() == "gemini"


def test_provider_override_picks_bedrock_even_when_gemini_is_default(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.setenv("AWS_BEARER_TOKEN_BEDROCK", "b")
    m = llm_mod.get_llm("bedrock")
    assert "bedrock-mantle" in str(m.openai_api_base)
    assert llm_mod.model_name(m) == llm_mod.DEFAULT_BEDROCK_MODEL


def test_model_override_env_does_not_leak_into_other_provider(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.setenv("AWS_BEARER_TOKEN_BEDROCK", "b")
    monkeypatch.setenv("NUDGE_LLM_MODEL", "gemini-something")
    assert llm_mod.model_name(llm_mod.get_llm()) == "gemini-something"
    assert llm_mod.model_name(llm_mod.get_llm("bedrock")) == llm_mod.DEFAULT_BEDROCK_MODEL


def test_available_providers_lists_only_those_with_keys(monkeypatch):
    assert llm_mod.available_providers() == []
    monkeypatch.setenv("AWS_BEARER_TOKEN_BEDROCK", "b")
    assert llm_mod.available_providers() == ["bedrock"]
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    assert llm_mod.available_providers() == ["gemini", "bedrock"]


def test_fewer_retries_can_be_requested(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    assert llm_mod.get_llm("gemini", max_retries=1).max_retries == 1
