from pydantic_settings import BaseSettings


class Setting(BaseSettings):
    JWT_SECRET_KEY: str = "changeme"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION: int = 3600


settings = Setting()
