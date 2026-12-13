import pytest

from nudge.sql_agent import llm as llm_mod

ENV = ("NUDGE_LLM_PROVIDER", "NUDGE_LLM_MODEL", "GEMINI_API_KEY", "NUDGE_LLM_BASE_URL", "NUDGE_LLM_API_KEY")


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
