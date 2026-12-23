"""Karten für Dashboards: trägt den Lader als Ressource in Home Assistant ein.

Der Lader steckt vollständig in der Adresse der Ressource. So braucht die App keinen Zugriff auf den
Konfigurationsordner, und die Karten selbst kommen immer passend zur Version aus der App.
"""

from pathlib import Path
from urllib.parse import quote, unquote

from .errors import Rejected
from .homeassistant import CommandFailed, HomeAssistant

LOADER = Path(__file__).parent / "web" / "cards-loader.js"
MARK = "// hausarbeit-karten"
SINCE = (2026, 11)  # ab hier dürfen alle Konten die Anmeldung bei einer App holen


def resource_url(slug: str) -> str:
    source = LOADER.read_text(encoding="utf-8").replace("APP_SLUG", slug)
    return "data:text/javascript;charset=utf-8," + quote(source)


def installed(ha: HomeAssistant) -> bool:
    return bool(_find(ha))


def install(ha: HomeAssistant, slug: str):
    if not slug:
        raise Rejected("Die App kennt ihre Adresse in Home Assistant nicht", 502)
    if ha.version() < SINCE:
        raise Rejected("Die Karten brauchen Home Assistant ab Version 2026.11", 409)
    if _find(ha):
        return update(ha, slug)
    try:
        ha.command("lovelace/resources/create", res_type="module", url=resource_url(slug))
    except CommandFailed as error:
        if error.code != "unknown_command":
            raise
        # Wer Ressourcen in der configuration.yaml pflegt, kann sie nur dort ändern.
        raise Rejected(
            "In Home Assistant werden Ressourcen in YAML verwaltet, die Karten lassen sich so nicht eintragen", 409
        ) from None


def update(ha: HomeAssistant, slug: str):
    """Bringt einen vorhandenen Eintrag auf den Stand dieser Version."""
    url = resource_url(slug)
    for resource in _find(ha):
        if slug and resource["url"] != url:
            ha.command("lovelace/resources/update", resource_id=resource["id"], url=url)


def remove(ha: HomeAssistant):
    for resource in _find(ha):
        ha.command("lovelace/resources/delete", resource_id=resource["id"])


def _find(ha: HomeAssistant) -> list[dict]:
    resources = ha.command("lovelace/resources")
    # In YAML gepflegte Einträge haben keine Kennung und lassen sich von hier nicht ändern.
    return [r for r in resources if "id" in r and unquote(r["url"]).partition(",")[2].startswith(MARK)]
