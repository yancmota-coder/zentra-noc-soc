from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "ZENTRA NOC API"
    app_env: str = "demo"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.2:3b"
    ai_language: str = "Português do Brasil"
    ai_timeout: float = 120.0
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def origins(self) -> list[str]:
        return [x.strip() for x in self.cors_origins.split(",") if x.strip()]

settings = Settings()
