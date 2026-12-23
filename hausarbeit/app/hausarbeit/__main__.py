import logging
import signal
import threading

from . import __version__, config
from .db import Database
from .homeassistant import RoomSync
from .server import App


def main():
    settings = config.load()
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(message)s",
    )
    app = App(settings, Database(settings.db_path), settings.address)
    # shutdown() wartet auf serve_forever() und muss deshalb in einem eigenen Thread laufen.
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=app.shutdown).start())
    if settings.ha_token:
        RoomSync(app).start()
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
