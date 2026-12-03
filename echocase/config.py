"""App settings, read from environment variables or the .env file."""

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


# Each field below is filled from an environment variable of the same name (case-insensitive),
# e.g. OPENAI_API_KEY in .env -> settings.openai_api_key. Fields not set use the default.
class Settings(BaseSettings):
    # Where to look: the .env file. extra="ignore": unknown variables in .env are not errors.
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # SecretStr hides the value when printed or logged (shows '**********').
    openai_api_key: SecretStr | None = None
    llm_model: str = "gpt-4.1-mini"  # model for fact extraction
    transcription_model: str = "gpt-4o-transcribe"  # model for speech-to-text


# Use this everywhere instead of building Settings() by hand.
def get_settings() -> Settings:
    return Settings()
