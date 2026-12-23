"""Einstellungen aus der Umgebung und den App-Optionen von Home Assistant."""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Config:
    data_dir: Path
    port: int = 8099
    dev: bool = False
    log_level: str = "info"
    ha_url: str = "http://supervisor/core/api"
    ha_token: str = field(default="", repr=False)
    panel: str = ""  # Pfad der App in Home Assistant

    @property
    def address(self) -> str:
        """Zum Entwickeln fehlt die Anmeldung, darum ist die App dann nur am eigenen Rechner erreichbar."""
        return "127.0.0.1" if self.dev else "0.0.0.0"  # noqa: S104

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
        ha_url=env.get("HA_URL", Config.ha_url),
        ha_token=env.get("SUPERVISOR_TOKEN", ""),
        # Der Rechnername der App ist ihre Kennung, und unter der steht sie in der Seitenleiste.
        panel="/" + env["HOSTNAME"].replace("-", "_") if "-" in env.get("HOSTNAME", "") else "",
    )
