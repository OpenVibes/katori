"""Settings from environment variables. Generic defaults; personal values live only in the server's .env."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from .sso import SsoSettings

REPO_DATA = Path(__file__).resolve().parent.parent / "data"


@dataclass
class Settings:
    data: Path = Path("/data")
    photos: Path | None = None
    food_dir: Path = Path("/app/data")
    bind: str = "0.0.0.0"
    port: int = 8670
    tz: str = "UTC"
    public_url: str = ""
    registration: str = "open"                      # closed: nobody new, not even by single sign-on
    session_days: int = 30
    ollama_url: str = "http://127.0.0.1:11434"
    local_model: str = "qwen3.5:9b"
    local_timeout_s: float = 180
    hook_url: str = ""
    hook_token: str = ""
    agent_wait_s: float = 90
    claim_s: float = 180
    give_up_s: float = 1800
    notify_url: str = ""
    notify_key: str = ""
    sso: SsoSettings = field(default_factory=SsoSettings)
    barcodes: bool = True
    off_url: str = "https://world.openfoodfacts.org"
    fake: bool = False
    run_background: bool = True

    @property
    def photo_dir(self) -> Path:
        return self.photos or self.data / "photos"

    @classmethod
    def from_env(cls) -> "Settings":
        e = os.environ.get

        def on(name: str, default: str) -> bool:
            return e(name, default).strip().lower() in ("1", "on", "true", "yes")

        food = e("KATORI_FOOD_DIR", "").strip()
        default_food = Path("/app/data") if Path("/app/data").is_dir() else REPO_DATA
        return cls(
            data=Path(e("KATORI_DATA", "/data")),
            photos=Path(e("KATORI_PHOTOS", "")) if e("KATORI_PHOTOS", "").strip() else None,
            food_dir=Path(food) if food else default_food,
            bind=e("KATORI_BIND", "0.0.0.0"),
            port=int(e("KATORI_PORT", "8670")),
            tz=e("KATORI_TZ", "UTC").strip() or "UTC",
            public_url=e("KATORI_PUBLIC_URL", "").strip().rstrip("/"),
            registration=e("KATORI_REGISTRATION", "open").strip().lower(),
            session_days=int(e("KATORI_SESSION_DAYS", "30")),
            ollama_url=e("KATORI_OLLAMA_URL", cls.ollama_url).strip().rstrip("/"),
            local_model=e("KATORI_LOCAL_MODEL", cls.local_model).strip(),
            local_timeout_s=float(e("KATORI_LOCAL_TIMEOUT_S", "180")),
            hook_url=e("KATORI_AGENT_HOOK_URL", "").strip(),
            hook_token=e("KATORI_AGENT_HOOK_TOKEN", "").strip(),
            agent_wait_s=float(e("KATORI_AGENT_WAIT_S", "90")),
            claim_s=float(e("KATORI_CLAIM_S", "180")),
            give_up_s=float(e("KATORI_GIVE_UP_S", "1800")),
            notify_url=e("NOTIFY_URL", "").strip(),
            notify_key=e("NOTIFY_KEY", "").strip(),
            sso=SsoSettings.from_env("KATORI", "katori"),
            barcodes=on("KATORI_BARCODES", "on"),
            fake=on("KATORI_FAKE_ANALYSER", "off"),
        )
