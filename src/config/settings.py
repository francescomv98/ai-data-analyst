from pathlib import Path
from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent

# The value of OPENAI_API_KEY in .env.example, before the user replaces it.
PLACEHOLDER_API_KEY = "your_openai_api_key"

MISSING_KEY_MESSAGE = (
    "OPENAI_API_KEY is not set. Copy .env.example to .env in the project root "
    "and replace '{placeholder}' with your OpenAI API key."
).format(placeholder=PLACEHOLDER_API_KEY)

class Settings(BaseSettings):
    app_name: str = "AI Data Analyst"
    app_version: str = "1.0.0"
    openai_api_key: str
    chat_model: str = "gpt-4.1-mini"
    log_directory: str = "logs"

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        # Keep working with .env files that still set options removed from the
        # app, such as UPLOAD_DIRECTORY.
        extra="ignore",
        str_strip_whitespace=True
    )

def load_settings() -> Settings:
    """
    Load the settings, stopping the app with a clear message when the API key
    is missing or still the placeholder from .env.example.
    """
    try:
        loaded = Settings()
    except ValidationError as e:
        if any(error["loc"] == ("openai_api_key",) for error in e.errors()):
            raise SystemExit(MISSING_KEY_MESSAGE) from None
        raise SystemExit(f"Invalid configuration in .env:\n{e}") from None

    if loaded.openai_api_key in ("", PLACEHOLDER_API_KEY):
        raise SystemExit(MISSING_KEY_MESSAGE)

    return loaded

settings = load_settings()
