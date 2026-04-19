from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    FAST_MODEL: str = "Llama-3.3-70B-Instruct"
    PREMIUM_MODEL: str = "Llama-3.3-70B-Instruct"
    FPT_AI_API_KEY: str = ""
    FPT_AI_BASE_URL: str = "https://mkp-api.fptcloud.com/v1"
    SUPABASE_URL: str = ""
    SUPABASE_KEY: str = ""
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"
    SUPABASE_DB_PASSWORD: str = ""

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()
