import pytest
from src.config.settings import MISSING_KEY_MESSAGE, PLACEHOLDER_API_KEY, load_settings

@pytest.mark.parametrize("api_key", [PLACEHOLDER_API_KEY, "  "])
def test_load_settings_rejects_placeholder_key(monkeypatch, api_key):
    # Environment variables take precedence over the .env file.
    monkeypatch.setenv("OPENAI_API_KEY", api_key)

    with pytest.raises(SystemExit, match="OPENAI_API_KEY is not set"):
        load_settings()

def test_load_settings_accepts_a_real_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")

    assert load_settings().openai_api_key == "sk-test"

def test_missing_key_message_explains_the_fix():
    assert ".env.example" in MISSING_KEY_MESSAGE
