"""Einstellungen aus der Umgebung und den App-Optionen von Home Assistant."""

import json
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    data_dir: Path
    port: int = 8099
    dev: bool = False
    log_level: str = "info"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "hausarbeit.db"


def load(env=os.environ) -> Config:
    data_dir = Path(env.get("DATA_DIR", "/data"))
    try:
        options = json.loads((data_dir / "options.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        options = {}
    return Config(
        data_dir=data_dir,
        port=int(env.get("PORT", "8099")),
        dev=env.get("HAUSARBEIT_DEV") == "1",
        log_level=str(options.get("log_level", "info")),
    )
