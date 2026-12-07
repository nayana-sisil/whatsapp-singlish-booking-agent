import json
import os
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Real WhatsApp traffic needs all four; without them only the web demo runs.
    whatsapp_access_token: str | None = None
    whatsapp_phone_number_id: str | None = None
    whatsapp_verify_token: str | None = None
    whatsapp_app_secret: str | None = None
    graph_api_version: str = "v23.0"

    llm_provider: Literal["anthropic", "google"] = "anthropic"
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-sonnet-5-5"
    anthropic_effort: Literal["low", "medium", "high", "xhigh", "max"] = "medium"
    google_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash-lite"

    # Service account key as raw JSON or a path to the key file. Unset means the SQLite demo calendar.
    google_credentials_json: str | None = None
    google_calendar_id: str | None = None

    admin_password: str | None = None
    brand_name: str = "Katha AI"

    timezone: str = "Asia/Colombo"
    checkpoint_db_path: str = "checkpoints.sqlite"
    app_db_path: str = "app.sqlite"
    knowledge_base_path: str = "business_knowledge.json"

    @property
    def whatsapp_enabled(self) -> bool:
        return all(
            (
                self.whatsapp_access_token,
                self.whatsapp_phone_number_id,
                self.whatsapp_verify_token,
                self.whatsapp_app_secret,
            )
        )


settings = Settings()
TZ = ZoneInfo(settings.timezone)
KNOWLEDGE: dict = json.loads(Path(settings.knowledge_base_path).read_text(encoding="utf-8"))


def save_knowledge(data: dict) -> None:
    # Mutated in place because tools, prompts and the calendar hold references to this dict.
    path = Path(settings.knowledge_base_path)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)
    KNOWLEDGE.clear()
    KNOWLEDGE.update(data)
