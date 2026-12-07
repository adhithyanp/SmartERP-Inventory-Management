from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+psycopg2://smarterp:smarterp@localhost:5432/smarterp"
    SECRET_KEY: str = "change-me-in-backend-dotenv-use-a-long-random-string"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    CORS_ORIGINS: str = "http://localhost:5173"

    # Optional LLM configuration (OpenAI, Gemini, Ollama or local built-in fallback)
    LLM_PROVIDER: str = "auto"  # auto | openai | gemini | ollama | local
    OPENAI_API_KEY: str | None = None
    GEMINI_API_KEY: str | None = None
    OLLAMA_BASE_URL: str | None = "http://localhost:11434"
    LLM_MODEL: str = "gpt-4o-mini"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


settings = Settings()
