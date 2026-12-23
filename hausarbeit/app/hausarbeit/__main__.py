import logging
import signal
import threading

from . import __version__, config
from .background import Background
from .db import Database
from .homeassistant import HomeAssistant
from .server import App


def main():
    settings = config.load()
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(message)s",
    )
    db = Database(settings.db_path)
    background = None
    if settings.ha_token:
        background = Background(db, HomeAssistant(settings.ha_url, settings.ha_token), settings.panel)
    app = App(settings, db, settings.address, background)
    # shutdown() wartet auf serve_forever() und muss deshalb in einem eigenen Thread laufen.
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=app.shutdown).start())
    if background:
        background.start()
    logging.info("Hausarbeit %s läuft auf Port %s", __version__, settings.port)
    try:
        app.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        app.server_close()
    logging.info("Hausarbeit beendet")


if __name__ == "__main__":
    main()
