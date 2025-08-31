from pydantic_settings import BaseSettings
from typing import Optional

class Settings():
    database_host: str
    database_port: int
    database_name: str
    database_user: str
    database_password: str
    openai_api_key: str

    @property
    def database_url(self):
        return (
            f"postgresql+asyncpg://{self.database_user}:{self.database_password}"
            f"@{self.database_host}:{self.database_port}/{self.database_name}"
        )

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"