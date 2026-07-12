from __future__ import annotations

import os
from dataclasses import dataclass

from sqlalchemy import URL


@dataclass(frozen=True)
class Settings:
    db_host: str
    db_port: int
    db_name: str
    db_username: str
    db_password: str

    @classmethod
    def from_env(cls) -> "Settings":
        password = os.getenv("DB_PASSWORD")
        if not password:
            raise RuntimeError("缺少 DB_PASSWORD 环境变量")
        return cls(
            db_host=os.getenv("DB_HOST", "localhost"),
            db_port=int(os.getenv("DB_PORT", "5432")),
            db_name=os.getenv("DB_NAME", "fund"),
            db_username=os.getenv("DB_USERNAME", "example_user"),
            db_password=password,
        )

    def sqlalchemy_url(self) -> URL:
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.db_username,
            password=self.db_password,
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )
