"""Eigene Bilder für die Stufen und Pokale von Monat und Jahr. Sie liegen in der Datenbank und damit im Backup."""

import base64
import binascii

from . import clock
from .errors import Rejected

SLOTS = range(1, 23)  # 1 bis 10 Stufen im Monat, 11 Monatspokal, 12 bis 21 Stufen im Jahr, 22 Jahrespokal
MAX_SIDE = 256
MAX_BYTES = 300 * 1024


def versions(con) -> dict[int, str]:
    return {row["slot"]: row["added_at"] for row in con.execute("SELECT slot, added_at FROM images")}


def load(con, slot: int) -> bytes:
    row = con.execute("SELECT png FROM images WHERE slot = ?", (slot,)).fetchone()
    if not row:
        raise Rejected("Dieses Bild gibt es nicht", 404)
    return row["png"]


def save(con, slot: int, data: dict):
    if slot not in SLOTS:
        raise Rejected("Diesen Platz gibt es nicht", 404)
    try:
        png = base64.b64decode(data.get("png"), validate=True)
    except (TypeError, ValueError, binascii.Error):
        raise Rejected("Bild ist ungültig") from None
    check(png)
    # Die volle Genauigkeit sorgt dafür, dass der Browser ein ersetztes Bild sofort neu lädt.
    con.execute(
        "INSERT OR REPLACE INTO images (slot, png, added_at) VALUES (?, ?, ?)", (slot, png, clock.now().isoformat())
    )


def remove_all(con):
    """Danach zeigt die App wieder die mitgelieferten Figuren."""
    con.execute("DELETE FROM images")


def check(png: bytes):
    if len(png) > MAX_BYTES:
        raise Rejected("Bild ist zu groß", 413)
    if png[:8] != b"\x89PNG\r\n\x1a\n" or png[12:16] != b"IHDR":
        raise Rejected("Bild ist kein PNG")
    width, height = int.from_bytes(png[16:20]), int.from_bytes(png[20:24])
    if not (0 < width <= MAX_SIDE and 0 < height <= MAX_SIDE):
        raise Rejected(f"Bild darf höchstens {MAX_SIDE} × {MAX_SIDE} Pixel haben")
