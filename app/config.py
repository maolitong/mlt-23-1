from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "博物馆藏品与借展流转管理系统"

    DATABASE_URL: str = "sqlite:///./museum.db"

    SECRET_KEY: str = "museum-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7

    DUAL_SIGNATURE_REQUIRED: bool = True

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
