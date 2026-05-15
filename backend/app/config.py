from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    MOOMOO_HOST: str = "127.0.0.1"
    MOOMOO_PORT: int = 11111

    IBKR_FLEX_TOKEN: str = ""
    IBKR_FLEX_QUERY_ID: str = ""

    SYFE_DATA_DIR: str = "../data/syfe"
    DATABASE_URL: str = "sqlite:///./portfolio.db"
    SYNC_INTERVAL_MINUTES: int = 30

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
