import pytest
from src.config.settings import MISSING_KEY_MESSAGE, PLACEHOLDER_API_KEY, Settings, load_settings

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

def test_load_settings_strips_the_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "  sk-test  ")

    assert load_settings().openai_api_key == "sk-test"

def test_settings_ignore_removed_options_in_env_file(tmp_path, monkeypatch):
    # Older .env files can still set UPLOAD_DIRECTORY, which no longer exists.
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    env_file = tmp_path / ".env"
    env_file.write_text("OPENAI_API_KEY=sk-test\nUPLOAD_DIRECTORY=data/uploads\n")

    assert Settings(_env_file=env_file).openai_api_key == "sk-test"
