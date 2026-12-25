"""HTTP-Server: liefert die Oberfläche und die API aus."""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import __version__, achievements, cards, clock, entries, images, settings, starter, stats, tasks, transfer
from .background import Background
from .config import Config
from .db import Database
from .errors import Rejected
from .persons import ensure_person, find_person, list_persons

log = logging.getLogger(__name__)

MAX_BODY = 64 * 1024
LIMITS = {"images": 2 * images.MAX_BYTES, "import": transfer.MAX_BODY}
INGRESS_IP = "172.30.32.2"  # nur Home Assistant darf die App aufrufen
WEB = Path(__file__).parent / "web"
# Feste Liste statt Dateisuche: Was hier nicht steht, wird nicht ausgeliefert.
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    **{
        f"/{name}": (name, "text/javascript; charset=utf-8")
        for name in (
            "achievements.js",
            "app.js",
            "api.js",
            "cards.js",
            "celebrate.js",
            "dialogs.js",
            "dom.js",
            "format.js",
            "history.js",
            "level.js",
            "settings.js",
            "tasks.js",
        )
    },
    # Mitgelieferte Figuren, solange niemand eigene hochgeladen hat.
    **{f"/figures/{slot}.png": (f"figures/{slot}.png", "image/png") for slot in images.SLOTS},
    "/icon.png": ("icon.png", "image/png"),
    **{f"/badges/{name}.png": (f"badges/{name}.png", "image/png") for name in achievements.PICTURES},
    "/cards.css": ("cards.css", "text/css; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}


def header_text(value: str | None) -> str:
    """Home Assistant schickt Namen als UTF-8, http.server liest Header als Latin-1 („Jörg“ → „JÃ¶rg“)."""
    if not value:
        return ""
    try:
        return value.encode("latin-1").decode("utf-8")
    except UnicodeError:
        return value


class App(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, config: Config, db: Database, address: str, background: Background | None = None):
        self.config = config
        self.db = db
        self.background = background
        super().__init__((address, config.port), Handler)


class Handler(BaseHTTPRequestHandler):
    server: App
    server_version = "Hausarbeit"
    sys_version = ""
    timeout = 30  # Sekunden, danach wird eine untätige Verbindung getrennt

    def log_message(self, format, *args):  # noqa: A002
        log.debug("%s %s", self.address_string(), format % args)

    def do_GET(self):
        self.handle_request(self.get)

    def do_POST(self):
        self.handle_request(self.change)

    do_PUT = do_POST
    do_DELETE = do_POST

    def handle_request(self, action):
        url = urlsplit(self.path)
        path = re.sub(r"/+", "/", url.path)
        try:
            if path != "/health" and not self.allowed():
                raise Rejected("Nur über Home Assistant erreichbar", 403)
            action(path, parse_qs(url.query))
        except Rejected as error:
            self.send_json({"error": str(error)}, error.status)
        except Exception:
            log.exception("Fehler bei %s %s", self.command, path)
            self.send_json({"error": "Interner Fehler, Details stehen im Protokoll der App"}, 500)

    def get(self, path: str, query: dict):
        if path == "/health":
            self.send_json({"status": "ok"})
        elif path == "/api/state":
            self.send_json(self.state(query))
        elif path == "/api/settings":
            self.person()
            self.send_json(self.settings())
        elif path == "/api/starter-set":
            self.person()
            with self.server.db.read() as con:
                self.send_json({"packs": starter.overview(con, self.rooms or {})})
        elif path == "/api/stats":
            me = self.person(query)
            with self.server.db.read() as con:
                result = stats.overview(con)
                own = achievements.overview(con, me["id"], result["boards"]["month"]["past"])
                self.send_json({**result, "me": me["id"], "achievements": own})
        elif match := re.fullmatch(r"/api/images/([0-9]{1,2})", path):
            with self.server.db.read() as con:
                self.send_body(200, images.load(con, int(match[1])), "image/png")
        elif path == "/api/export":
            self.export(before_import="vor-import" in query)
        elif path == "/api/entries":
            self.send_json(self.history(query))
        elif path in STATIC:
            name, content_type = STATIC[path]
            self.send_body(200, (WEB / name).read_bytes(), content_type)
        else:
            raise Rejected("Nicht gefunden", 404)

    def change(self, path: str, query: dict):
        data = self.read_json(LIMITS.get(path.split("/")[2] if path.count("/") > 1 else "", MAX_BODY))
        me = self.person(query)["id"]
        # Aus /api/tasks/7/archive wird ("POST /api/tasks/:id/archive", 7).
        number = re.search(r"/([0-9]{1,18})(?=/|$)", path)
        item = int(number[1]) if number else 0
        route = f"{self.command} {path.replace(number[0], '/:id', 1) if number else path}"
        if route == "POST /api/persons/:id/test":
            self.send_test(item)
            return self.send_json({})
        if path == "/api/cards":
            self.set_cards()
            return self.send_json({})
        result = {}
        with self.server.db.write() as con:
            match route:
                case "POST /api/tasks":
                    result["id"] = tasks.create(con, data)
                case "PUT /api/tasks/:id":
                    tasks.update(con, item, data)
                case "POST /api/tasks/:id/archive":
                    tasks.set_archived(con, item, True)
                case "POST /api/tasks/:id/restore":
                    tasks.set_archived(con, item, False)
                case "POST /api/starter-set":
                    starter.add(con, data, self.rooms or {})
                case "POST /api/entries":
                    before = achievements.overview(con, me, [])
                    result["id"] = entries.create(con, data, me)
                    result["earned"] = achievements.earned(before, achievements.overview(con, me, []))
                case "PUT /api/entries/:id":
                    entries.update(con, item, data)
                case "DELETE /api/entries/:id":
                    entries.set_removed(con, item, True)
                case "POST /api/entries/:id/restore":
                    entries.set_removed(con, item, False)
                case "PUT /api/images/:id":
                    images.save(con, item, data)
                case "DELETE /api/images":
                    images.remove_all(con)
                case "POST /api/import":
                    transfer.replace(con, data, self.server.config.data_dir)
                case "PUT /api/settings":
                    settings.save(con, data)
                case _:
                    raise Rejected("Nicht gefunden", 404)
            if self.rooms is not None:
                tasks.link_rooms(con, self.rooms)
        if self.server.background:
            self.server.background.wake()
        self.send_json(result)

    def read_json(self, limit: int) -> dict:
        # Fremde Webseiten können JSON nicht ohne Rückfrage des Browsers schicken, einfache Formulare schon.
        if self.headers.get_content_type() != "application/json":
            raise Rejected("JSON erwartet", 415)
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if not 0 <= length <= limit:
            raise Rejected("Anfrage ist zu groß oder ohne gültige Länge", 413)
        try:
            data = json.loads(self.rfile.read(length))
        except TimeoutError:
            raise Rejected("Die Anfrage kam nicht vollständig an", 408) from None
        except ValueError:
            data = None
        if not isinstance(data, dict):
            raise Rejected("Ungültige Anfrage")
        return data

    def export(self, before_import: bool):
        self.person()
        name = "hausarbeit-vor-import" if before_import else f"hausarbeit-{clock.local_day(clock.now())}"
        if before_import:
            try:
                body = (self.server.config.data_dir / transfer.SAFETY_COPY).read_bytes()
            except FileNotFoundError:
                raise Rejected("Es gab noch keinen Import", 404) from None
        else:
            with self.server.db.read() as con:
                body = json.dumps(transfer.export(con), ensure_ascii=False).encode()
        disposition = {"Content-Disposition": f'attachment; filename="{name}.json"'}
        self.send_body(200, body, "application/json; charset=utf-8", disposition)

    def history(self, query: dict) -> dict:
        before = None
        if "before" in query:
            finished_at, _, entry = query["before"][0].rpartition("_")
            if not entry.isdecimal() or len(entry) > 18:
                raise Rejected("Ungültige Seite")
            before = (finished_at, int(entry))
        with self.server.db.read() as con:
            return entries.history(con, removed=query.get("removed") == ["1"], before=before)

    @property
    def rooms(self) -> dict[str, str] | None:
        return self.server.background and self.server.background.rooms

    def settings(self) -> dict:
        background = self.server.background
        phones = cards_installed = None
        if background:
            try:
                phones = background.ha.phones()
                cards_installed = cards.installed(background.ha)
            except OSError as error:
                log.warning("Handys und Karten konnten nicht gelesen werden: %s", error)
        with self.server.db.read() as con:
            return {
                **settings.load(con),
                "available": phones,  # None heißt: Home Assistant ist nicht erreichbar
                "cards": cards_installed,
                "connected": bool(background and background.connected),
                "persons": list_persons(con),
                "imported": (self.server.config.data_dir / transfer.SAFETY_COPY).exists(),
            }

    def send_test(self, person_id: int):
        if not self.server.background:
            raise Rejected("Keine Verbindung zu Home Assistant", 502)
        self.server.background.reminders.test(person_id)

    def set_cards(self):
        background = self.server.background
        if not background:
            raise Rejected("Keine Verbindung zu Home Assistant", 502)
        try:
            if self.command == "POST":
                cards.install(background.ha, background.app)
            elif self.command == "DELETE":
                cards.remove(background.ha)
            else:
                raise Rejected("Nicht gefunden", 404)
        except OSError as error:
            log.warning("Karten: %s", error)
            raise Rejected("Home Assistant ist gerade nicht erreichbar", 502) from None

    def allowed(self) -> bool:
        return self.server.config.dev or self.client_address[0] == INGRESS_IP

    def person(self, query: dict | None = None) -> dict:
        """Wer die App öffnet, macht mit. Wer nur eine Karte im Dashboard sieht (card=1), bleibt ohne Kennung."""
        user_id = self.headers.get("X-Remote-User-Id")
        name = header_text(self.headers.get("X-Remote-User-Display-Name") or self.headers.get("X-Remote-User-Name"))
        if not user_id and self.server.config.dev:
            user_id, name = "dev", "Testperson"
        if not user_id:
            raise Rejected("Home Assistant hat keine angemeldete Person übermittelt", 401)
        if query and "card" in query:
            return find_person(self.server.db, user_id) or {"id": None}
        return ensure_person(self.server.db, user_id, name)

    def state(self, query: dict) -> dict:
        me = self.person(query)
        with self.server.db.read() as con:
            return {
                "version": __version__,
                "me": me if me["id"] else None,
                "persons": list_persons(con),
                "rooms": sorted((self.rooms or {}).values(), key=str.casefold),
                "tasks": tasks.list_tasks(con),
            }

    def send_json(self, data, status=200):
        self.send_body(status, json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def send_body(self, status, body: bytes, content_type: str, headers: dict | None = None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store" if content_type.startswith("application/json") else "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)
